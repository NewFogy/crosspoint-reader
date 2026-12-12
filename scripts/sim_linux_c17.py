# Used by the Linux simulator envs (platformio.simulator.ini).
# GCC 15 compiles C as C23 by default, where bool, true and false are keywords, so
# the QR code library's own typedefs for them fail. Compile C sources as C17, the
# default of older GCC releases. C++ is not affected.
Import("env")  # noqa: F821 - provided by PlatformIO's SCons environment

env.Append(CFLAGS=["-std=gnu17"])
