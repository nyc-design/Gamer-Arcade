#version 450
// Draws one triangle that covers the target. `transform` maps the target's 0..1 coordinates
// to the source texture's, which is how the layer crops, flips and turns the picture.
layout(push_constant) uniform Constants {
    vec4 linear;
    vec2 offset;
    float tint;
} constants;
layout(location = 0) out vec2 source;
layout(location = 1) out vec2 target;
void main() {
    target = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    source = mat2(constants.linear.xy, constants.linear.zw) * target + constants.offset;
    gl_Position = vec4(target * 2.0 - 1.0, 0.0, 1.0);
}
