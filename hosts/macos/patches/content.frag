#version 450
layout(input_attachment_index = 0, binding = 0) uniform subpassInput source;
layout(location = 0) out vec4 rgba;
void main() {
    rgba = subpassLoad(source).bgra;
}
