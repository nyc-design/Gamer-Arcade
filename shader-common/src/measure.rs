//! Reads a measurement of where a program shows one screen of a picture.
//!
//! The hook and the layer repeat the program's own draws with a pattern in the picture's place,
//! whose red rises with the picture's x and whose green rises with its y, both from a quarter of
//! full brightness to full brightness. Where the pattern lands gives the size, the directions in
//! which red and green rise there give the turn, and the values they rise between give the part
//! of the screen that is shown.
//!
//! A program may change the colours it reads, or mix the picture with another one (SameBoy mixes
//! it with the frame before). So the draws are also repeated with a black, a grey and a white
//! texture in the picture's place. Between black and white, every colour of the pattern is known
//! exactly, whatever the program adds to it or multiplies it by. A program may do that sum on
//! colours raised to a power, as one that mixes light does; where grey comes out between black
//! and white gives that power.

use crate::areas::Area;

/// The pattern's colours may lie this far from a straight line, in steps of 255, and no further.
const PROBE_BEND: f32 = 4.0;
/// A pixel at least this bright in any colour shows the pattern, whose darkest value is 64.
const PROBE_LIT: u8 = 24;
/// The first search for the pattern looks at every pixel of this many in each direction.
const PROBE_STEP: usize = 8;
/// A screen is shown at least this many pixels large in each direction.
const PROBE_SMALLEST: usize = 16;
/// A colour that differs by less than this between the black and the white texture, in steps of
/// 255, does not show the picture there.
const RESPONSE_SMALLEST: i32 = 32;
/// The level of the grey texture, as a part of full brightness.
pub const GREY: f32 = 128.0 / 255.0;
/// The power is looked for between these two, and taken from at most this many colours.
const POWERS: (f32, f32) = (0.25, 4.0);
const POWER_SAMPLES: usize = 256;
/// A power this close to 1 is taken to be 1, which a program that only adds and multiplies has.
const POWER_PLAIN: f32 = 0.1;
/// Black must come out at least this bright for a colour to say anything about the power.
const POWER_FLOOR: u8 = 16;

/// How a screen lies in its picture: a point (x, y) of the upright screen, each from 0 to 1, is
/// at `linear * (x, y) + offset` of the screen's area in the picture. `linear` holds the two
/// columns of a matrix whose entries are 0, 1 or -1, so a turn is a quarter turn or a flip.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Turn {
    pub linear: [f32; 4],
    pub offset: [f32; 2],
}

impl Turn {
    pub const UPRIGHT: Turn = Turn {
        linear: [1.0, 0.0, 0.0, 1.0],
        offset: [0.0, 0.0],
    };

    /// True when the screen's width lies along the picture's height.
    pub fn swaps(&self) -> bool {
        self.linear[0] == 0.0
    }

    /// The turn that takes a point of the area in the picture back to the upright screen.
    pub fn inverse(&self) -> Turn {
        let [a, b, c, d] = self.linear;
        let [x, y] = self.offset;
        Turn {
            linear: [a, c, b, d],
            offset: [-(a * x + b * y), -(c * x + d * y)],
        }
    }
}

/// Where the program shows one screen of a picture.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Placement {
    /// The size in window pixels at which the upright screen is shown.
    pub size: (u32, u32),
    pub turn: Turn,
}

/// What a measurement found: where the pattern is shown, and the part of the pattern that is
/// shown, as its left, top, right and bottom edges, each from 0 to 1 of the pattern.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Measured {
    pub placement: Placement,
    pub part: [f32; 4],
    /// For the picture's red, green and blue, the colour in which the program shows each. A
    /// program may keep a picture with red and blue exchanged and exchange them when it draws
    /// (melonDS does); `CHANNELS_AS_STORED` is the order of a program that does not.
    pub channels: [usize; 3],
}

pub const CHANNELS_AS_STORED: [usize; 3] = [0, 1, 2];

/// The RGBA pixels that a measurement read back, each slice one window large.
#[derive(Clone, Copy)]
pub struct Reading<'a> {
    /// The program's draws with the pattern in the picture's place.
    pub pattern: &'a [u8],
    /// The same draws with plain textures in the picture's place. Without them the pattern's
    /// colours are taken as they were read, which is only right for a program that shows the
    /// picture's colours unchanged.
    pub references: Option<References<'a>>,
}

/// The program's draws with a black, a white and a grey texture (of level `GREY`) in the
/// picture's place.
#[derive(Clone, Copy)]
pub struct References<'a> {
    pub black: &'a [u8],
    pub white: &'a [u8],
    pub grey: &'a [u8],
}

/// Returns the power to which the program raises the picture's colours before it adds to them
/// and multiplies them, and to whose inverse it raises the result. `colours` gives, for some
/// colours of some pixels, what black, grey and white came out as. Returns 1 for a program that
/// uses no power, and when the colours do not tell.
fn power(colours: impl Iterator<Item = (u8, u8, u8)>) -> f32 {
    let part = |level: u8| level as f32 / 255.0;
    let mut found: Vec<f32> = colours
        .filter_map(|(black, grey, white)| {
            let (black, grey, white) = (part(black), part(grey), part(white));
            // Zero at the power with which grey lies where the grey level belongs.
            let miss = |power: f32| {
                (grey.powf(power) - black.powf(power)) / (white.powf(power) - black.powf(power))
                    - GREY.powf(power)
            };
            let (mut low, mut high) = POWERS;
            if miss(low).signum() == miss(high).signum() {
                return None;
            }
            for _ in 0..16 {
                let middle = (low + high) / 2.0;
                match miss(middle).signum() == miss(low).signum() {
                    true => low = middle,
                    false => high = middle,
                }
            }
            Some((low + high) / 2.0)
        })
        .collect();
    if found.len() < 8 {
        return 1.0;
    }
    found.sort_by(f32::total_cmp);
    let middle = found[found.len() / 2];
    match (middle - 1.0).abs() < POWER_PLAIN {
        true => 1.0,
        false => middle,
    }
}

/// Fits a straight line through `values`, which are a colour of the pattern at the pixels from
/// `first` on along a row or column, and returns the pattern's coordinate, from 0 to 1, at the
/// two edges `from` and `to`. Returns nothing when the values do not lie on a line.
fn edges(values: &[i32], first: usize, from: usize, to: usize) -> Option<(f32, f32)> {
    let count = values.len() as f32;
    let middle = |index: usize| (first + index) as f32 + 0.5;
    let mean_position = (0..values.len()).map(middle).sum::<f32>() / count;
    let mean_value = values.iter().sum::<i32>() as f32 / count;
    let (mut above, mut below) = (0.0, 0.0);
    for (index, value) in values.iter().enumerate() {
        let offset = middle(index) - mean_position;
        above += offset * (*value as f32 - mean_value);
        below += offset * offset;
    }
    if below == 0.0 {
        return None;
    }
    let slope = above / below;
    let line = |position: f32| mean_value + slope * (position - mean_position);
    let straight = values
        .iter()
        .enumerate()
        .all(|(index, value)| (line(middle(index)) - *value as f32).abs() <= PROBE_BEND);
    // The pattern runs from a quarter of full brightness to full brightness.
    let coordinate = |position: usize| (line(position as f32) / 255.0 - 0.25) / 0.75;
    straight.then(|| (coordinate(from), coordinate(to)))
}

/// Returns the texels of `area` that the part `part` of it covers. An edge that the measurement
/// puts close to a texel's edge is taken to be there, and any other is moved outward, so that
/// the result holds all that is shown.
pub fn part_of(area: Area, part: [f32; 4]) -> Area {
    let edge = |fraction: f32, side: u32, low: bool| {
        let exact = fraction * side as f32;
        let texel = match (exact - exact.round()).abs() < 0.3 {
            true => exact.round(),
            false if low => exact.floor(),
            false => exact.ceil(),
        };
        (texel.max(0.0) as u32).min(side)
    };
    let (left, right) = (
        edge(part[0], area.width, true),
        edge(part[2], area.width, false),
    );
    let (top, bottom) = (
        edge(part[1], area.height, true),
        edge(part[3], area.height, false),
    );
    Area {
        x: area.x + left.min(area.width - 1),
        y: area.y + top.min(area.height - 1),
        width: right.saturating_sub(left).max(1),
        height: bottom.saturating_sub(top).max(1),
    }
}

/// Finds the pattern in `reading`, whose slices are `width` by `height` RGBA pixels, and returns
/// where it is shown, the part of it that is shown, and its turn. `bottom_row_first` says that the
/// slices begin with the bottom row of the window, as OpenGL reads it, and not with the top row.
/// The error says in a few words why there is no measurement; it is for a debugging log.
pub fn measure(
    reading: &Reading,
    width: usize,
    height: usize,
    bottom_row_first: bool,
) -> Result<Measured, &'static str> {
    let length = width * height * 4;
    let complete = |pixels: &[u8]| pixels.len() >= length;
    if !complete(reading.pattern)
        || !reading.references.is_none_or(|references| {
            complete(references.black) && complete(references.white) && complete(references.grey)
        })
    {
        return Err("a reading is smaller than the window");
    }
    let index_of = |x: usize, y: usize| {
        let row = if bottom_row_first { height - 1 - y } else { y };
        (row * width + x) * 4
    };
    // The power comes from colours all over the window in which the picture clearly shows.
    let power = reading.references.map_or(1.0, |references| {
        let rows = (0..height).step_by(PROBE_STEP);
        let pixels = rows.flat_map(|y| (0..width).step_by(PROBE_STEP).map(move |x| (x, y)));
        let colours = pixels.flat_map(|(x, y)| {
            let index = index_of(x, y);
            (index..index + 3).map(|colour| {
                (
                    references.black[colour],
                    references.grey[colour],
                    references.white[colour],
                )
            })
        });
        power(
            colours
                .filter(|&(black, _, white)| {
                    black >= POWER_FLOOR && white as i32 - black as i32 >= RESPONSE_SMALLEST
                })
                .take(POWER_SAMPLES),
        )
    });
    let raised: Vec<f32> = (0..=255)
        .map(|level| (level as f32 / 255.0).powf(power))
        .collect();
    let at = |x: usize, y: usize| {
        let index = index_of(x, y);
        [0, 1, 2].map(|colour| {
            let shown = reading.pattern[index + colour];
            let Some(references) = reading.references else {
                return shown as i32;
            };
            // Where the pattern's colour lies between what black and what white came out as.
            let (low, high) = (
                references.black[index + colour],
                references.white[index + colour],
            );
            if (high as i32 - low as i32).abs() < RESPONSE_SMALLEST {
                return 0;
            }
            if power == 1.0 {
                let (shown, low, high) = (shown as i32, low as i32, high as i32);
                return ((shown - low) * 255 / (high - low)).clamp(0, 255);
            }
            let raised = |level: u8| raised[level as usize];
            let part = (raised(shown) - raised(low)) / (raised(high) - raised(low));
            (part.clamp(0.0, 1.0).powf(1.0 / power) * 255.0).round() as i32
        })
    };
    let lit = |x: usize, y: usize| {
        let [red, green, blue] = at(x, y);
        red.max(green).max(blue) >= PROBE_LIT as i32
    };
    // Find roughly where the pattern is, then follow its middle row and column to its edges.
    let (mut left, mut right, mut top, mut bottom) = (usize::MAX, 0, usize::MAX, 0);
    for y in (0..height).step_by(PROBE_STEP) {
        for x in (0..width).step_by(PROBE_STEP) {
            if lit(x, y) {
                left = left.min(x);
                right = right.max(x);
                top = top.min(y);
                bottom = bottom.max(y);
            }
        }
    }
    if left == usize::MAX {
        return Err("the pattern is nowhere in the window");
    }
    let (middle_x, middle_y) = ((left + right) / 2, (top + bottom) / 2);
    if !lit(middle_x, middle_y) {
        return Err("the pattern is not one rectangle");
    }
    let (mut left, mut right, mut top, mut bottom) = (middle_x, middle_x, middle_y, middle_y);
    while left > 0 && lit(left - 1, middle_y) {
        left -= 1;
    }
    while right + 1 < width && lit(right + 1, middle_y) {
        right += 1;
    }
    while top > 0 && lit(middle_x, top - 1) {
        top -= 1;
    }
    while bottom + 1 < height && lit(middle_x, bottom + 1) {
        bottom += 1;
    }
    let size = (right - left + 1, bottom - top + 1);
    if size.0 < PROBE_SMALLEST || size.1 < PROBE_SMALLEST {
        return Err("the pattern is shown too small");
    }
    // Compare the colours an eighth in from each edge, where filtering at the edge has no part.
    let (inset_x, inset_y) = (size.0 / 8, size.1 / 8);
    let (west, east) = (at(left + inset_x, middle_y), at(right - inset_x, middle_y));
    let (north, south) = (at(middle_x, top + inset_y), at(middle_x, bottom - inset_y));
    // For each colour, how much it changes across the pattern and down it.
    let change = |colour: usize| (east[colour] - west[colour], south[colour] - north[colour]);
    let clear = |along: i32, across: i32| along.abs() >= 32 && along.abs() >= 2 * across.abs();
    let start = |rise: f32| if rise < 0.0 { 1.0 } else { 0.0 };
    // The colours between the insets along the middle row and the middle column.
    let row = |colour: usize| -> Vec<i32> {
        let pixels = left + inset_x..=right - inset_x;
        pixels.map(|x| at(x, middle_y)[colour]).collect()
    };
    let column = |colour: usize| -> Vec<i32> {
        let pixels = top + inset_y..=bottom - inset_y;
        pixels.map(|y| at(middle_x, y)[colour]).collect()
    };
    let along_row = |values: Vec<i32>| edges(&values, left + inset_x, left, right + 1);
    let along_column = |values: Vec<i32>| edges(&values, top + inset_y, top, bottom + 1);
    // The pattern's red rises with x, its green with y, and its blue is full. The program may show
    // them in other colours, so each order is tried, the stored order first.
    const ORDERS: [[usize; 3]; 6] = [
        [0, 1, 2],
        [2, 1, 0],
        [1, 0, 2],
        [0, 2, 1],
        [1, 2, 0],
        [2, 0, 1],
    ];
    let (mut across, mut down) = ((0.0, 0.0), (0.0, 0.0));
    let found = ORDERS.into_iter().find_map(|channels| {
        let (red, green) = (change(channels[0]), change(channels[1]));
        let full = [west, east, north, south]
            .iter()
            .all(|pixel| pixel[channels[2]] >= 224);
        if !full {
            return None;
        }
        if clear(red.0, red.1) && clear(green.1, green.0) {
            (across, down) = (
                along_row(row(channels[0]))?,
                along_column(column(channels[1]))?,
            );
            let (x, y) = (red.0.signum() as f32, green.1.signum() as f32);
            let turn = Turn {
                linear: [x, 0.0, 0.0, y],
                offset: [start(x), start(y)],
            };
            Some((turn, channels))
        } else if clear(red.1, red.0) && clear(green.0, green.1) {
            // The picture's x runs down the window and its y runs across.
            (across, down) = (
                along_column(column(channels[0]))?,
                along_row(row(channels[1]))?,
            );
            let (x, y) = (red.1.signum() as f32, green.0.signum() as f32);
            let turn = Turn {
                linear: [0.0, y, x, 0.0],
                offset: [start(x), start(y)],
            };
            Some((turn, channels))
        } else {
            None
        }
    });
    let (turn, channels) = found.ok_or("the pattern's colours do not rise along its sides")?;
    let part = [
        across.0.min(across.1),
        down.0.min(down.1),
        across.0.max(across.1),
        down.0.max(down.1),
    ];
    Ok(Measured {
        placement: Placement {
            size: (size.0 as u32, size.1 as u32),
            turn,
        },
        part: part.map(|edge| edge.clamp(0.0, 1.0)),
        channels,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A reading of the pattern alone, without the black and the white texture.
    fn alone(pattern: &[u8]) -> Reading<'_> {
        Reading {
            pattern,
            references: None,
        }
    }

    /// A window of `window` pixels that shows the pattern in the rectangle at `corner` of `size`
    /// pixels. `picture_of` gives the picture's point, each coordinate from 0 to 1, that is
    /// shown at a point of the rectangle.
    fn window(
        window: (usize, usize),
        corner: (usize, usize),
        size: (usize, usize),
        picture_of: impl Fn(f32, f32) -> (f32, f32),
    ) -> Vec<u8> {
        let mut pixels = vec![0; window.0 * window.1 * 4];
        for y in 0..size.1 {
            for x in 0..size.0 {
                let point = (
                    (x as f32 + 0.5) / size.0 as f32,
                    (y as f32 + 0.5) / size.1 as f32,
                );
                let (u, v) = picture_of(point.0, point.1);
                let index = ((corner.1 + y) * window.0 + corner.0 + x) * 4;
                // Rounded to the nearest level, as a graphics card writes a colour.
                pixels[index] = (255.0 * (0.25 + 0.75 * u)).round() as u8;
                pixels[index + 1] = (255.0 * (0.25 + 0.75 * v)).round() as u8;
                pixels[index + 2] = 255;
            }
        }
        pixels
    }

    #[test]
    fn exchanged_colours_are_measured() {
        let mut pixels = window((640, 480), (37, 51), (400, 300), |x, y| (x, y));
        for pixel in pixels.chunks_mut(4) {
            pixel.swap(0, 2);
        }
        let measured = measure(&alone(&pixels), 640, 480, false).unwrap();
        assert_eq!(measured.channels, [2, 1, 0]);
        assert_eq!(measured.placement.turn, Turn::UPRIGHT);
        assert_eq!(measured.placement.size, (400, 300));
    }

    #[test]
    fn an_upright_screen_is_measured() {
        let pixels = window((640, 480), (37, 51), (400, 300), |x, y| (x, y));
        let measured = measure(&alone(&pixels), 640, 480, false).unwrap();
        assert_eq!(
            measured.placement,
            Placement {
                size: (400, 300),
                turn: Turn::UPRIGHT
            }
        );
        let whole = Area {
            x: 0,
            y: 0,
            width: 256,
            height: 192,
        };
        assert_eq!(part_of(whole, measured.part), whole);
    }

    #[test]
    fn a_flipped_screen_is_measured() {
        let pixels = window((640, 480), (0, 0), (640, 480), |x, y| (x, 1.0 - y));
        let placement = measure(&alone(&pixels), 640, 480, false).unwrap().placement;
        assert_eq!(placement.size, (640, 480));
        assert_eq!(
            placement.turn,
            Turn {
                linear: [1.0, 0.0, 0.0, -1.0],
                offset: [0.0, 1.0]
            }
        );
    }

    #[test]
    fn a_screen_on_its_side_is_measured() {
        // The picture's x runs up the window and its y runs across, as a quarter turn does.
        let pixels = window((853, 480), (226, 0), (400, 240), |x, y| (1.0 - y, x));
        let placement = measure(&alone(&pixels), 853, 480, false).unwrap().placement;
        assert_eq!(placement.size, (400, 240));
        let turn = placement.turn;
        assert_eq!(
            turn,
            Turn {
                linear: [0.0, 1.0, -1.0, 0.0],
                offset: [1.0, 0.0]
            }
        );
        assert!(turn.swaps());
        // A point of the window's rectangle goes to the picture and back.
        let forward = |x: f32, y: f32, turn: Turn| {
            let [a, b, c, d] = turn.linear;
            (
                a * x + c * y + turn.offset[0],
                b * x + d * y + turn.offset[1],
            )
        };
        let (u, v) = forward(0.25, 0.75, turn);
        assert_eq!((u, v), (0.25, 0.25));
        assert_eq!(forward(u, v, turn.inverse()), (0.25, 0.75));
    }

    #[test]
    fn the_shown_part_of_a_picture_is_measured() {
        // DuckStation shows 320 by 240 texels of the 1024 by 512 video memory, from (0, 256).
        let pixels = window((800, 610), (0, 5), (800, 600), |x, y| {
            (x * 0.3125, 0.5 + y * 0.46875)
        });
        let measured = measure(&alone(&pixels), 800, 610, false).unwrap();
        assert_eq!(measured.placement.size, (800, 600));
        let memory = Area {
            x: 0,
            y: 0,
            width: 1024,
            height: 512,
        };
        assert_eq!(
            part_of(memory, measured.part),
            Area {
                x: 0,
                y: 256,
                width: 320,
                height: 240
            }
        );
    }

    #[test]
    fn a_picture_mixed_as_light_is_measured() {
        // SameBoy raises the frame and the frame before to the power 2.2, mixes them with a weight
        // that changes from one row of the picture to the next, and raises the sum to 1 / 2.2.
        // The picture is 160 by 144 texels, shown eight times as large at (40, 16).
        let (width, height) = (1360, 1184);
        let other = |x: usize, y: usize| ((x * 7 + y * 13) % 200) as f32 / 255.0 + 0.2;
        let shown = |texture: &dyn Fn(f32, f32) -> [f32; 3]| -> Vec<u8> {
            let mut pixels = vec![0; width * height * 4];
            for y in 0..144 * 8 {
                for x in 0..160 * 8 {
                    let (column, row) = (x / 8, y / 8);
                    let weight = if row % 2 == 0 { 0.6 } else { 0.4 };
                    let texel = texture((column as f32 + 0.5) / 160.0, (row as f32 + 0.5) / 144.0);
                    let index = ((16 + y) * width + 40 + x) * 4;
                    for colour in 0..3 {
                        let light = weight * texel[colour].powf(2.2)
                            + (1.0 - weight) * other(column, row).powf(2.2);
                        pixels[index + colour] = (light.powf(1.0 / 2.2) * 255.0).round() as u8;
                    }
                }
            }
            pixels
        };
        let level = |part: f32| (255.0 * (0.25 + 0.75 * part)).round() / 255.0;
        let pattern = shown(&|x, y| [level(x), level(y), 1.0]);
        let black = shown(&|_, _| [0.0; 3]);
        let white = shown(&|_, _| [1.0; 3]);
        let grey = shown(&|_, _| [GREY; 3]);
        let reading = Reading {
            pattern: &pattern,
            references: Some(References {
                black: &black,
                white: &white,
                grey: &grey,
            }),
        };
        let measured = measure(&reading, width, height, false).unwrap();
        assert_eq!(measured.placement.size, (1280, 1152));
        assert_eq!(measured.placement.turn, Turn::UPRIGHT);
        let whole = Area {
            x: 0,
            y: 0,
            width: 160,
            height: 144,
        };
        assert_eq!(part_of(whole, measured.part), whole);
    }

    #[test]
    fn an_edge_between_texels_is_moved_outward() {
        let area = Area {
            x: 100,
            y: 0,
            width: 200,
            height: 100,
        };
        // 10.5 to 150.1 texels across, and 0.2 to 99.5 texels down.
        assert_eq!(
            part_of(area, [0.0525, 0.002, 0.7505, 0.995]),
            Area {
                x: 110,
                y: 0,
                width: 140,
                height: 100
            }
        );
    }

    #[test]
    fn nothing_or_two_rectangles_give_no_measurement() {
        assert!(measure(&alone(&vec![0; 640 * 480 * 4]), 640, 480, false).is_err());
        let mut pixels = window((640, 480), (0, 0), (200, 200), |x, y| (x, y));
        let second = window((640, 480), (400, 200), (200, 200), |x, y| (x, y));
        for (pixel, other) in pixels.iter_mut().zip(second) {
            *pixel = (*pixel).max(other);
        }
        assert!(measure(&alone(&pixels), 640, 480, false).is_err());
    }

    #[test]
    fn a_picture_mixed_with_another_is_measured() {
        // The program shows half of the picture's colour plus a quarter-bright other picture, in
        // a rectangle of 400 by 300 pixels at (37, 51).
        let inside = |index: usize| {
            let (x, y) = (index % 640, index / 640);
            (37..437).contains(&x) && (51..351).contains(&y)
        };
        let mixed = |texture: &[u8]| -> Vec<u8> {
            let mut pixels = vec![0; 640 * 480 * 4];
            for (index, pixel) in pixels.chunks_mut(4).enumerate() {
                for colour in 0..3 {
                    pixel[colour] = match inside(index) {
                        true => texture[index * 4 + colour] / 2 + 64,
                        false => 64,
                    };
                }
            }
            pixels
        };
        let pattern = mixed(&window((640, 480), (37, 51), (400, 300), |x, y| (x, y)));
        let black = mixed(&vec![0; 640 * 480 * 4]);
        let white = mixed(&vec![255; 640 * 480 * 4]);
        let grey = mixed(&vec![128; 640 * 480 * 4]);
        assert!(measure(&alone(&pattern), 640, 480, false).is_err());
        let reading = Reading {
            pattern: &pattern,
            references: Some(References {
                black: &black,
                white: &white,
                grey: &grey,
            }),
        };
        let measured = measure(&reading, 640, 480, false).unwrap();
        assert_eq!(measured.placement.size, (400, 300));
        assert_eq!(measured.placement.turn, Turn::UPRIGHT);
        assert_eq!(measured.channels, CHANNELS_AS_STORED);
        let whole = Area {
            x: 0,
            y: 0,
            width: 160,
            height: 144,
        };
        assert_eq!(part_of(whole, measured.part), whole);
    }
}
