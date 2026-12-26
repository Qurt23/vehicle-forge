// SPDX-License-Identifier: GPL-3.0-only
// Windows shell entry. Keep setup and download policy in the existing bootstrap.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <intrin.h>

// Keep MSVC's bounds checks without linking a C runtime.
__declspec(noreturn) void __cdecl __report_rangecheckfailure(void) {
    __fastfail(FAST_FAIL_RANGE_CHECK_FAILURE);
}

static WCHAR root[32768], shell[32768];
static WCHAR launch[] = L"cmd.exe /d /v:off /s /c \"\".\\Start Vehicle Forge.cmd\"\"";
static WCHAR check[] = L"cmd.exe /d /v:off /s /c \"\".\\Start Vehicle Forge.cmd\" --verify-offline\"";
static STARTUPINFOW startup;
static PROCESS_INFORMATION child;

void WINAPI start(void) {
    int argc = 0;
    LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    BOOL offline = argv && argc == 2 && !lstrcmpW(argv[1], L"--verify-offline");
    BOOL valid = argv && (argc == 1 || offline);
    if (argv) LocalFree(argv);
    if (!valid) ExitProcess(ERROR_INVALID_PARAMETER);

    DWORD n = GetModuleFileNameW(NULL, root, ARRAYSIZE(root));
    UINT m = GetSystemDirectoryW(shell, ARRAYSIZE(shell));
    if (!n || n >= ARRAYSIZE(root) || !m || m + ARRAYSIZE(L"\\cmd.exe") > ARRAYSIZE(shell))
        goto fail;
    while (n && root[n-1] != L'\\') --n;
    if (!n || root[0] == L'\\') goto fail; // cmd cannot use UNC working directories
    root[n] = 0;
    lstrcatW(shell, L"\\cmd.exe");
    startup.cb = sizeof(startup);
    // No directory name or caller-supplied argument is interpreted by cmd.
    if (!CreateProcessW(shell, offline ? check : launch, NULL, NULL, FALSE,
                        offline ? CREATE_NO_WINDOW : CREATE_NEW_CONSOLE,
                        NULL, root, &startup, &child)) goto fail;
    CloseHandle(child.hThread);
    DWORD code = ERROR_GEN_FAILURE;
    if (WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(child.hProcess, &code);
    CloseHandle(child.hProcess);
    if (!code || offline) ExitProcess(code);
fail:
    if (!offline) MessageBoxW(NULL, L"Extract the complete ZIP to a local folder, then open VehicleForge.exe there. "
                              L"You can also run Start Vehicle Forge.cmd to see setup details.",
                              L"Vehicle Forge", MB_ICONERROR);
    ExitProcess(ERROR_GEN_FAILURE);
}
