// Stub for the public tree (Project Resurrection, #1365). The PC port's
// original teto_assets.h embeds images and a sound whose licence is not
// clear, so it is not published. One-byte arrays keep configurator.cpp
// building: the launcher then runs without the mascot images and sound.
#pragma once

inline constexpr unsigned char kTetoFullPng[1] = {0};
inline constexpr unsigned char kTetoPearPng[1] = {0};
inline constexpr unsigned char kTetoVoiceWav[1] = {0};
