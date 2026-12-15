#version 450
// Draws one triangle that covers the viewport. `linear` and `offset` take a point of the
// viewport, from 0 to 1, to a point of the sampled image; that is how the layer crops, flips
// and turns a picture.
layout(push_constant) uniform Constants {
    vec4 linear;
    vec2 offset;
    float gamma;
} constants;
layout(location = 0) out vec2 source;
void main() {
    vec2 target = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    source = mat2(constants.linear.xy, constants.linear.zw) * target + constants.offset;
    gl_Position = vec4(target * 2.0 - 1.0, 0.0, 1.0);
}
