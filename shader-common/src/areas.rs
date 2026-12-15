//! How a game picture is divided into the screens of the system.

/// A rectangle of texels inside a game picture that holds one screen of the system.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Area {
    pub x: u32,
    pub y: u32,
    pub width: u32,
    pub height: u32,
}

impl Area {
    /// Where this area of a picture of `size` texels lies once the picture is `destination` texels large.
    pub fn scaled(self, size: (u32, u32), destination: (u32, u32)) -> Area {
        let along = |position: u32, from: u32, to: u32| {
            ((position as u64 * to as u64 + from as u64 / 2) / from.max(1) as u64) as u32
        };
        let x = along(self.x, size.0, destination.0);
        let y = along(self.y, size.1, destination.1);
        Area {
            x,
            y,
            width: (along(self.x + self.width, size.0, destination.0) - x).max(1),
            height: (along(self.y + self.height, size.1, destination.1) - y).max(1),
        }
    }
}

/// Says how a game picture of `size` texels is made up, given the `native` size of one screen of the system.
/// Returns the multiple by which the emulator enlarged the picture (1 when none), and the area of each screen.
///
/// An emulator of a system with two screens may keep both in one texture, one above the other or side by side,
/// with a few texels between them: melonDS keeps two 256x192 screens in 256x386. Each is then its own area, so
/// that a preset sees one screen at its native size. Any other picture is one area.
pub fn screen_areas(size: (u32, u32), native: Option<(u32, u32)>) -> (u32, Vec<Area>) {
    let whole = Area {
        x: 0,
        y: 0,
        width: size.0,
        height: size.1,
    };
    let Some(native) = native else {
        return (1, vec![whole]);
    };
    // Two screens above each other: the width is a whole multiple of one screen, the height holds two screens
    // and a gap smaller than half a screen.
    if size.0.is_multiple_of(native.0) {
        let multiple = size.0 / native.0;
        let screen_height = native.1 * multiple;
        if size.1 >= 2 * screen_height && size.1 - 2 * screen_height < screen_height / 2 {
            let second = Area {
                y: size.1 - screen_height,
                height: screen_height,
                ..whole
            };
            let first = Area {
                height: screen_height,
                ..whole
            };
            return (multiple, vec![first, second]);
        }
    }
    // Two screens side by side, by the same rule with width and height exchanged.
    if size.1.is_multiple_of(native.1) {
        let multiple = size.1 / native.1;
        let screen_width = native.0 * multiple;
        if size.0 >= 2 * screen_width && size.0 - 2 * screen_width < screen_width / 2 {
            let second = Area {
                x: size.0 - screen_width,
                width: screen_width,
                ..whole
            };
            let first = Area {
                width: screen_width,
                ..whole
            };
            return (multiple, vec![first, second]);
        }
    }
    if size.0.is_multiple_of(native.0) && size.0 / native.0 >= 2 {
        return (size.0 / native.0, vec![whole]);
    }
    (1, vec![whole])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn area(x: u32, y: u32, width: u32, height: u32) -> Area {
        Area {
            x,
            y,
            width,
            height,
        }
    }

    #[test]
    fn one_screen_is_one_area() {
        assert_eq!(
            screen_areas((240, 160), None),
            (1, vec![area(0, 0, 240, 160)])
        );
        assert_eq!(
            screen_areas((240, 160), Some((240, 160))),
            (1, vec![area(0, 0, 240, 160)])
        );
        assert_eq!(
            screen_areas((720, 480), Some((240, 160))),
            (3, vec![area(0, 0, 720, 480)])
        );
        // A size that is no multiple of the native size is left alone.
        assert_eq!(
            screen_areas((1000, 700), Some((240, 160))),
            (1, vec![area(0, 0, 1000, 700)])
        );
    }

    #[test]
    fn two_screens_in_one_texture_are_two_areas() {
        // melonDS: two 256x192 screens with 2 rows between them, and the same enlarged 3 times.
        assert_eq!(
            screen_areas((256, 386), Some((256, 192))),
            (1, vec![area(0, 0, 256, 192), area(0, 194, 256, 192)])
        );
        assert_eq!(
            screen_areas((768, 1158), Some((256, 192))),
            (3, vec![area(0, 0, 768, 576), area(0, 582, 768, 576)])
        );
        assert_eq!(
            screen_areas((512, 192), Some((256, 192))),
            (1, vec![area(0, 0, 256, 192), area(256, 0, 256, 192)])
        );
    }

    #[test]
    fn scaled_areas_fill_the_output() {
        let (_, areas) = screen_areas((256, 386), Some((256, 192)));
        let first = areas[0].scaled((256, 386), (369, 556));
        let second = areas[1].scaled((256, 386), (369, 556));
        assert_eq!(first, area(0, 0, 369, 277));
        assert_eq!(second.y + second.height, 556);
        assert!(second.y >= first.height);
    }
}
