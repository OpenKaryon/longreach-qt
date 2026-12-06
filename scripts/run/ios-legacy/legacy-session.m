// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 OpenKaryon
// Native host runner. API declarations are the MIT-licensed iossim header
// from Qt Creator v3.0.0, kept separately with its original license.
#import <Cocoa/Cocoa.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include "iossim-reference/iphonesimulatorremoteclient__iphonesimulatorremoteclient.h"

@interface LongreachSessionObserver : NSObject <DTiPhoneSimulatorSessionDelegate> {
@public
    BOOL started;
    BOOL ended;
    BOOL failed;
    pid_t applicationPID;
}
@end

@implementation LongreachSessionObserver
- (void)session:(DTiPhoneSimulatorSession *)session didStart:(BOOL)didStart withError:(NSError *)error
{
    started = didStart;
    failed = !didStart || error != nil;
    applicationPID = [[session simulatedApplicationPID] intValue];
    fprintf(stdout, "SESSION_STARTED started=%d pid=%d error=%s\n", didStart,
            (int)applicationPID, error ? [[error description] UTF8String] : "none");
    fflush(stdout);
}
- (void)session:(DTiPhoneSimulatorSession *)session didEndWithError:(NSError *)error
{
    (void)session;
    ended = YES;
    // This framework also reports ordinary process termination as Code 1.
    // It does not expose waitpid status. The collector still requires a fresh
    // recorded main return, matching PID, and independently observed exit.
    BOOL applicationQuit = error && [[error domain] isEqualToString:@"DTiPhoneSimulatorErrorDomain"]
        && [error code] == 1;
    if (error && !applicationQuit) failed = YES;
    fprintf(stdout, "SESSION_END_KIND: %s\n", error ? (applicationQuit ? "application_quit_status_unknown" : "error") : "no_error");
    fprintf(stdout, "SESSION_ENDED error=%s\n", error ? [[error description] UTF8String] : "none");
    fflush(stdout);
}
@end

int main(int argc, char **argv)
{
    if (argc < 6) {
        fprintf(stderr, "usage: legacy-session SDK_PATH APP_PATH STDOUT_PATH STDERR_PATH TIMEOUT [APP_ARGS...]\n");
        return 2;
    }
    NSAutoreleasePool *pool = [[NSAutoreleasePool alloc] init];
    [NSApplication sharedApplication];
    const char *selectedDeveloper = getenv("LONGREACH_DEVELOPER_DIR");
    NSString *developer = selectedDeveloper && *selectedDeveloper
        ? [NSString stringWithUTF8String:selectedDeveloper] : @"/Developer";
    if (![developer isAbsolutePath]) {
        fprintf(stderr, "Developer directory must be absolute\n");
        [pool drain];
        return 2;
    }
    NSString *framework = [developer stringByAppendingPathComponent:
        @"Platforms/iPhoneSimulator.platform/Developer/Library/PrivateFrameworks/iPhoneSimulatorRemoteClient.framework"];
    NSBundle *remote = [NSBundle bundleWithPath:framework];
    if (!remote || ![remote load]) {
        fprintf(stderr, "Cannot load the installed Apple Simulator session framework\n");
        [pool drain];
        return 2;
    }
    Class rootClass = NSClassFromString(@"DTiPhoneSimulatorSystemRoot");
    Class appClass = NSClassFromString(@"DTiPhoneSimulatorApplicationSpecifier");
    Class configClass = NSClassFromString(@"DTiPhoneSimulatorSessionConfig");
    Class sessionClass = NSClassFromString(@"DTiPhoneSimulatorSession");
    if (!rootClass || !appClass || !configClass || !sessionClass) {
        fprintf(stderr, "Installed Simulator framework lacks the expected session classes\n");
        [pool drain];
        return 2;
    }
    NSString *sdkPath = [NSString stringWithUTF8String:argv[1]];
    DTiPhoneSimulatorSystemRoot *root = [rootClass rootWithSDKPath:sdkPath];
    if (!root || ![[root sdkRootPath] isEqualToString:sdkPath]) {
        fprintf(stderr, "Installed Simulator did not resolve the requested SDK path\n");
        [pool drain];
        return 2;
    }
    NSString *appPath = [NSString stringWithUTF8String:argv[2]];
    DTiPhoneSimulatorSessionConfig *config = [[[configClass alloc] init] autorelease];
    [config setSimulatedSystemRoot:root];
    [config setApplicationToSimulateOnStart:[appClass specifierWithApplicationPath:appPath]];
    [config setSimulatedApplicationShouldWaitForDebugger:NO];
    NSMutableArray *arguments = [NSMutableArray array];
    int i;
    for (i = 6; i < argc; ++i)
        [arguments addObject:[NSString stringWithUTF8String:argv[i]]];
    [config setSimulatedApplicationLaunchArgs:arguments];
    NSString *home = [NSString stringWithFormat:@"%@/Library/Application Support/iPhone Simulator/%@",
                     NSHomeDirectory(), [root sdkVersion]];
    NSMutableDictionary *environment = [NSMutableDictionary dictionaryWithObjectsAndKeys:
        home, @"CFFIXED_USER_HOME", home, @"IPHONE_SHARED_RESOURCES_DIRECTORY", home, @"HOME",
        sdkPath, @"IPHONE_SIMULATOR_ROOT", sdkPath, @"DYLD_ROOT_PATH",
        sdkPath, @"DYLD_FRAMEWORK_PATH", sdkPath, @"DYLD_LIBRARY_PATH", @"YES", @"NSUnbufferedIO", nil];
    if (getenv("LONGREACH_TRACE_RUNTIME_LIBRARIES"))
        [environment setObject:@"1" forKey:@"DYLD_PRINT_LIBRARIES"];
    const char *resultPath = getenv("LONGREACH_NATIVE_RESULT");
    if (resultPath && *resultPath)
        [environment setObject:[NSString stringWithUTF8String:resultPath] forKey:@"LONGREACH_NATIVE_RESULT"];
    const char *runIdentifier = getenv("LONGREACH_ARTIFACT_RUN");
    if (runIdentifier && *runIdentifier)
        [environment setObject:[NSString stringWithUTF8String:runIdentifier] forKey:@"LONGREACH_ARTIFACT_RUN"];
    const char *temporaryDirectory = getenv("TMPDIR");
    if (temporaryDirectory && *temporaryDirectory)
        [environment setObject:[NSString stringWithUTF8String:temporaryDirectory] forKey:@"TMPDIR"];
    [config setSimulatedApplicationLaunchEnvironment:environment];
    [config setSimulatedApplicationStdOutPath:[NSString stringWithUTF8String:argv[3]]];
    [config setSimulatedApplicationStdErrPath:[NSString stringWithUTF8String:argv[4]]];
    [config setLocalizedClientName:@"Longreach Qt shared applications"];
    int deviceFamily = [[root sdkVersion] isEqualToString:@"3.2"] ? 2 : 1;
    if ([config respondsToSelector:@selector(setSimulatedDeviceFamily:)]) {
        [config setSimulatedDeviceFamily:[NSNumber numberWithInt:deviceFamily]];
        fprintf(stdout, "SESSION_DEVICE_FAMILY %d\n", deviceFamily);
    } else if (deviceFamily == 2) {
        fprintf(stderr, "Simulator configuration cannot select required iPad family\n");
        [pool drain];
        return 2;
    }
    double timeout = atof(argv[5]);
    if (timeout <= 0 || timeout > 3600) {
        fprintf(stderr, "Timeout must be in (0, 3600]\n");
        [pool drain];
        return 2;
    }
    LongreachSessionObserver *observer = [[LongreachSessionObserver alloc] init];
    DTiPhoneSimulatorSession *session = [[sessionClass alloc] init];
    [session setDelegate:observer];
    NSError *error = nil;
    fprintf(stdout, "SESSION_REQUEST sdk=%s app=%s\n", [[root sdkVersion] UTF8String], [appPath UTF8String]);
    fflush(stdout);
    if (![session requestStartWithConfig:config timeout:30 error:&error]) {
        fprintf(stderr, "Session request failed: %s\n", error ? [[error description] UTF8String] : "unknown");
        [session setDelegate:nil];
        [session release];
        [observer release];
        [pool drain];
        return 2;
    }
    NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:timeout];
    BOOL pidGone = NO;
    BOOL timedOut = NO;
    while (!observer->failed) {
        [[NSRunLoop currentRunLoop] runMode:NSDefaultRunLoopMode beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
        if (observer->started && observer->applicationPID > 0) {
            errno = 0;
            pidGone = kill(observer->applicationPID, 0) == -1 && errno == ESRCH;
            if (pidGone) break;
        }
        if (observer->ended) break;
        if ([deadline timeIntervalSinceNow] <= 0) { timedOut = YES; break; }
    }
    if (timedOut) {
        fprintf(stderr, "SESSION_TIMEOUT: ending this runner's own Simulator session\n");
        [session requestEndWithTimeout:5];
    }
    fprintf(stdout, "SESSION_RESULT started=%d ended=%d pid_gone=%d forced=%d application_exit_code=UNKNOWN\n",
            observer->started, observer->ended, pidGone, timedOut);
    fflush(stdout);
    int result = timedOut ? 124 : (!observer->started || observer->failed ? 2 : 0);
    [session setDelegate:nil];
    [session release];
    [observer release];
    [pool drain];
    return result;
}
