#version 450
layout(push_constant) uniform Constants {
    vec4 linear;
    vec2 offset;
    float tint;
} constants;
layout(set = 0, binding = 0) uniform sampler2D picture;
layout(location = 0) in vec2 source;
layout(location = 1) in vec2 target;
layout(location = 0) out vec4 colour;
void main() {
    colour = texture(picture, source);
    // Test aid: darken red and blue in the top half, to show which pictures the layer replaced.
    if (constants.tint > 0.0 && target.y < 0.5) colour.rb *= 0.25;
}
