# Building the Vulkan picture layer

[The Vulkan picture layer](../docs/vulkan-picture.md) describes the rule, controls, limits and guest measurements. Build from this directory with GCC, libc and Vulkan headers (`vulkan-headers` on Arch). The test needs no GPU.

```sh
build=$(mktemp -d)
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -pthread -shared -fPIC picture.c -o "$build/libgamer_vulkan_picture.so"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -pthread test.c -o "$build/test"
"$build/test"
"$build/test" --bench
```

The image installs the library and `VkLayer_GAMER_picture.json` at the paths in [the Dockerfile](../image/Dockerfile). Run the emulator as the normal guest user with the following environment. Do not set `VK_LAYER_PATH` or `VK_INSTANCE_LAYERS` for this implicit layer.

```sh
ENABLE_VKSLANG=1 ENABLE_GAMER_VULKAN_PICTURE=1 VKSLANG_PRESET=/tmp/sl/scanline.slangp VKSLANG_SOURCE_RES=640x480 program
```
