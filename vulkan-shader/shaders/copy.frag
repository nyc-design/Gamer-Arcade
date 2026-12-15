#version 450
layout(push_constant) uniform Constants {
    vec4 linear;
    vec2 offset;
    float gamma;
} constants;
layout(set = 0, binding = 0) uniform sampler2D picture;
layout(location = 0) in vec2 source;
layout(location = 0) out vec4 colour;
void main() {
    // 2 draws the measuring pattern of probe.rs: red rises with x and green with y, from a
    // quarter of full brightness so that every pixel of it is told from black.
    if (constants.gamma > 1.5) {
        colour = vec4(0.25 + 0.75 * source, 1.0, 1.0);
        return;
    }
    colour = texture(picture, source);
    // Above 0 encodes linear values as sRGB, and below 0 decodes them; see shade.rs.
    if (constants.gamma > 0.0) {
        colour.rgb = mix(colour.rgb * 12.92, 1.055 * pow(colour.rgb, vec3(1.0 / 2.4)) - 0.055,
                         step(0.0031308, colour.rgb));
    } else if (constants.gamma < 0.0) {
        colour.rgb = mix(colour.rgb / 12.92, pow((colour.rgb + 0.055) / 1.055, vec3(2.4)),
                         step(0.04045, colour.rgb));
    }
}
