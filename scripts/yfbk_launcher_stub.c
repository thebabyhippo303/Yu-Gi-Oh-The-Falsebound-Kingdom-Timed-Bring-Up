// SPDX-License-Identifier: GPL-3.0-only
// Native Windows GUI launcher stub for the all-in-one Yu-Gi-Oh! The Falsebound Kingdom package (zero console flash, zero system Python needed).
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>

static void die(const wchar_t* msg) {
    MessageBoxW(NULL, msg, L"Yu-Gi-Oh! The Falsebound Kingdom", MB_ICONERROR | MB_OK);
}

static int file_exists(const wchar_t* path) {
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, LPWSTR lpCmdLine, int nCmdShow) {
    (void)hInst; (void)hPrev; (void)nCmdShow;
    wchar_t exe[MAX_PATH * 4];
    DWORD n = GetModuleFileNameW(NULL, exe, (DWORD)(sizeof(exe) / sizeof(exe[0])));
    if (n == 0 || n >= sizeof(exe) / sizeof(exe[0])) {
        die(L"Could not determine FalseboundKingdom.exe path.");
        return 1;
    }
    wchar_t* slash = NULL;
    for (wchar_t* p = exe; *p; ++p) {
        if (*p == L'\\' || *p == L'/') slash = p;
    }
    if (!slash) {
        die(L"Invalid FalseboundKingdom.exe directory.");
        return 1;
    }
    *slash = L'\0';

    wchar_t pyw[MAX_PATH * 4];
    wchar_t script[MAX_PATH * 4];
    wchar_t cmd[MAX_PATH * 12];
    _snwprintf(pyw, sizeof(pyw) / sizeof(pyw[0]), L"%s\\app\\python\\pythonw.exe", exe);
    _snwprintf(script, sizeof(script) / sizeof(script[0]), L"%s\\app\\launcher\\launcher.py", exe);
    if (!file_exists(pyw)) {
        die(L"Bundled Python runtime is missing: app\\python\\pythonw.exe\nRe-extract the complete Windows package.");
        return 1;
    }
    if (!file_exists(script)) {
        die(L"Launcher script is missing: app\\launcher\\launcher.py\nRe-extract the complete Windows package.");
        return 1;
    }
    // Set FBK_WORK=<exe_dir>\work only if caller (e.g. the NSIS single-file wrapper) did not override it.
    wchar_t existing[8];
    if (GetEnvironmentVariableW(L"FBK_WORK", existing, 8) == 0 && GetLastError() == ERROR_ENVVAR_NOT_FOUND) {
        wchar_t work[MAX_PATH * 4];
        _snwprintf(work, sizeof(work) / sizeof(work[0]), L"%s\\work", exe);
        SetEnvironmentVariableW(L"FBK_WORK", work);
    }
    if (lpCmdLine && lpCmdLine[0]) {
        _snwprintf(cmd, sizeof(cmd) / sizeof(cmd[0]), L"\"%s\" -I \"%s\" %s", pyw, script, lpCmdLine);
    } else {
        _snwprintf(cmd, sizeof(cmd) / sizeof(cmd[0]), L"\"%s\" -I \"%s\"", pyw, script);
    }
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);
    if (!CreateProcessW(pyw, cmd, NULL, NULL, FALSE, 0, NULL, exe, &si, &pi)) {
        die(L"Failed to start bundled Python launcher (app\\python\\pythonw.exe).");
        return 1;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
