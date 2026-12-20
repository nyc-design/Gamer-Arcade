#version 450

layout(push_constant) uniform Push {
    vec4 SourceSize;
    vec4 OutputSize;
} params;

layout(std140, set = 0, binding = 0) uniform UBO {
    mat4 MVP;
} global;

#pragma stage vertex
layout(location = 0) in vec4 Position;
layout(location = 1) in vec2 TexCoord;
layout(location = 0) out vec2 vTexCoord;
layout(location = 1) out float vPhase;
void main() {
    gl_Position = global.MVP * Position;
    vTexCoord = TexCoord;
    // Each light and dark pair needs at least two rows of the displayed game picture.
    float cycles = min(params.SourceSize.y, params.OutputSize.y * 0.5);
    vPhase = TexCoord.y * cycles * 6.28318530718;
}

#pragma stage fragment
layout(location = 0) in vec2 vTexCoord;
layout(location = 1) in float vPhase;
layout(location = 0) out vec4 FragColor;
layout(set = 0, binding = 1) uniform sampler2D Source;
void main() {
    vec4 colour = texture(Source, vTexCoord);
    float gain = 0.875 + 0.125 * sin(vPhase);
    FragColor = vec4(colour.rgb * gain, colour.a);
}
