// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// UIKit lifecycle glue; the application's existing main/checks stay unchanged.
#import <UIKit/UIKit.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int longreachRecordedMain(int argc, char **argv);
static int sharedArgc;
static char **sharedArgv;
static const char *resultArgument;
static const char *runArgument;
static const char *temporaryArgument;

@interface LongreachSharedApplicationDelegate : NSObject <UIApplicationDelegate>
- (void)runSharedMain;
@end

@implementation LongreachSharedApplicationDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options
{
    (void)application;
    (void)options;
    // Let UIApplication finish registering the launch before entering shared code.
    [self performSelector:@selector(runSharedMain) withObject:nil afterDelay:0.1];
    return YES;
}
- (void)runSharedMain
{
    const char *previous = getenv("LONGREACH_NATIVE_RESULT");
    printf("BOOTSTRAP_ENV_NATIVE_RESULT: %s\n", previous ? previous : "missing");
    printf("BOOTSTRAP_ARG_NATIVE_RESULT: %s\n", resultArgument ? resultArgument : "missing");
    if (resultArgument) setenv("LONGREACH_NATIVE_RESULT", resultArgument, 1);
    if (runArgument) setenv("LONGREACH_ARTIFACT_RUN", runArgument, 1);
    if (temporaryArgument) setenv("TMPDIR", temporaryArgument, 1);
    fflush(stdout);
    const int result = longreachRecordedMain(sharedArgc, sharedArgv);
    fflush(NULL);
    exit(result);
}
@end

int main(int argc, char **argv)
{
    sharedArgc = 0;
    sharedArgv = static_cast<char **>(calloc(static_cast<size_t>(argc) + 1, sizeof(char *)));
    if (!sharedArgv) return 2;
    const char resultPrefix[] = "--longreach-native-result=";
    const char runPrefix[] = "--longreach-artifact-run=";
    const char temporaryPrefix[] = "--longreach-temp-dir=";
    for (int i = 0; i < argc; ++i) {
        if (strncmp(argv[i], resultPrefix, sizeof(resultPrefix) - 1) == 0)
            resultArgument = strdup(argv[i] + sizeof(resultPrefix) - 1);
        else if (strncmp(argv[i], runPrefix, sizeof(runPrefix) - 1) == 0)
            runArgument = strdup(argv[i] + sizeof(runPrefix) - 1);
        else if (strncmp(argv[i], temporaryPrefix, sizeof(temporaryPrefix) - 1) == 0)
            temporaryArgument = strdup(argv[i] + sizeof(temporaryPrefix) - 1);
        else sharedArgv[sharedArgc++] = argv[i];
    }
    NSAutoreleasePool *pool = [[NSAutoreleasePool alloc] init];
    const int result = UIApplicationMain(sharedArgc, sharedArgv, nil, @"LongreachSharedApplicationDelegate");
    [pool drain];
    return result;
}
