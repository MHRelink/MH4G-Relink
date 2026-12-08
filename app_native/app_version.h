#pragma once
// The app's version, as android/app/build.gradle's versionName says it (the credits show it): change the two together
#define MH4U_APP_VERSION "1.0.2"
// The app's name, as the credits, the settings' files and the chat say it
#ifdef _WIN32
#define MH4U_APP_NAME "MH4U for PC"
#else
#define MH4U_APP_NAME "MH4U for Android"
#endif

#ifdef __ANDROID__
#include "android_profile.h"
inline const char* app_display_name() { return android_profile().display_name.c_str(); }
inline const char* app_version() { return android_profile().version.c_str(); }
#else
inline const char* app_display_name() { return MH4U_APP_NAME; }
inline const char* app_version() { return MH4U_APP_VERSION; }
#endif
