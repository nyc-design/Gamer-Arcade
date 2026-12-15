#version 450
// Test shader: turns the top half of the picture red-tinted and leaves the bottom half alone.
// A picture that comes out with the tint at the bottom means the hook hands librashader the picture upside down.

layout(push_constant) uniform Push {
    vec4 SourceSize;
    float TINT;
} params;

#pragma parameter TINT "Tint strength" 1.0 0.0 1.0 0.1

layout(std140, set = 0, binding = 0) uniform UBO {
    mat4 MVP;
} global;

#pragma stage vertex
layout(location = 0) in vec4 Position;
layout(location = 1) in vec2 TexCoord;
layout(location = 0) out vec2 vTexCoord;
void main() {
    gl_Position = global.MVP * Position;
    vTexCoord = TexCoord;
}

#pragma stage fragment
layout(location = 0) in vec2 vTexCoord;
layout(location = 0) out vec4 FragColor;
layout(set = 0, binding = 1) uniform sampler2D Source;
void main() {
    vec4 colour = texture(Source, vTexCoord);
    FragColor = vTexCoord.y < 0.5 ? mix(colour, vec4(1.0, 0.0, 0.0, 1.0), 0.5 * params.TINT) : colour;
}
