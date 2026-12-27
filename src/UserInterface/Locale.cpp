#include "StdAfx.h"
#include "Locale.h"
#include "PythonApplication.h"
#include "resource.h"
#include "EterBase/CRC32.h"

#include <windowsx.h>
#include <string>
#include <vector>
#include <utf8.h>

char MULTI_LOCALE_PATH_COMMON[256] = "locale/common";
char MULTI_LOCALE_PATH[256] = "locale/en";
char MULTI_LOCALE_NAME[256] = "en";

void LoadConfig(const char* fileName)
{
	strncpy_s(MULTI_LOCALE_NAME, "en", _TRUNCATE);
	_snprintf_s(MULTI_LOCALE_PATH, _countof(MULTI_LOCALE_PATH), _TRUNCATE, "locale/%s", MULTI_LOCALE_NAME);

	auto fp = fopen(fileName, "rt");
	if (!fp)
		return;

	char line[256] = {};
	if (fgets(line, sizeof(line) - 1, fp))
	{
		char name[256] = {};
		if (sscanf(line, "%255s", name) == 1)
		{
			strncpy_s(MULTI_LOCALE_NAME, name, _TRUNCATE);
			_snprintf_s(MULTI_LOCALE_PATH, _countof(MULTI_LOCALE_PATH), _TRUNCATE, "locale/%s", MULTI_LOCALE_NAME);
		}
	}
	fclose(fp);
}

unsigned GetGuildLastExp(int level)
{
	static const int GUILD_LEVEL_MAX = 20;
	static DWORD GUILD_EXP_LIST[GUILD_LEVEL_MAX + 1] =
	{
		0,
		6000UL,
		18000UL,
		36000UL,
		64000UL,
		94000UL,
		130000UL,
		172000UL,
		220000UL,
		274000UL,
		334000UL,
		400000UL,
		600000UL,
		840000UL,
		1120000UL,
		1440000UL,
		1800000UL,
		2600000UL,
		3200000UL,
		4000000UL,
		16800000UL,
	};

	// Fix: Correct the condition to ensure 'level' is within valid bounds
	if (level < 0 || level > GUILD_LEVEL_MAX)
	{
		return 0;
	}

	return GUILD_EXP_LIST[level];
}

int GetSkillPower(unsigned level)
{
	static const unsigned SKILL_POWER_NUM = 50;
	if (level >= SKILL_POWER_NUM)
	{
		return 0;
	}

	static unsigned SKILL_POWERS[SKILL_POWER_NUM] =
	{
		0,
		5,  6,  8, 10, 12,
		14, 16, 18, 20, 22,
		24, 26, 28, 30, 32,
		34, 36, 38, 40, 50,
		52, 54, 56, 58, 60,
		63, 66, 69, 72, 82,
		85, 88, 91, 94, 98,
		102, 106, 110, 115, 125,
		125,
	};

	return SKILL_POWERS[level];
}

const char* GetLocaleName()
{
	return MULTI_LOCALE_NAME;
}

const char* GetLocalePath()
{
	return MULTI_LOCALE_PATH;
}

const char* GetLocalePathCommon()
{
	return MULTI_LOCALE_PATH_COMMON;
}

bool IsRTL()
{
	return (0 == _stricmp(MULTI_LOCALE_NAME, "ae"));
}

int StringCompareCI(LPCSTR szStringLeft, LPCSTR szStringRight, size_t sizeLength)
{
	return strnicmp (szStringLeft, szStringRight, sizeLength);
}

// [F-04a] Neustart nach Sprachwechsel ------------------------------------------------
static bool s_bRestartRequested = false;
static std::string s_stRestartFailMessage;

void RequestClientRestart(const char* c_szFailMessageUtf8)
{
	s_bRestartRequested = true;
	s_stRestartFailMessage = c_szFailMessageUtf8 ? c_szFailMessageUtf8 : "";
}

void RestartClientIfRequested()
{
	if (!s_bRestartRequested)
		return;

	s_bRestartRequested = false;

	// gleiche Programmdatei, gleiche Befehlszeile, gleicher Arbeitsordner (config/, pack/)
	std::vector<wchar_t> exePath(MAX_PATH);
	DWORD dwLen = 0;
	for (;;)
	{
		dwLen = GetModuleFileNameW(nullptr, exePath.data(), (DWORD) exePath.size());
		if (dwLen == 0 || dwLen < exePath.size() || exePath.size() >= 32768)
			break;
		exePath.resize(exePath.size() * 2);
	}

	bool bStarted = false;
	if (dwLen > 0)
	{
		std::wstring commandLine = GetCommandLineW();
		std::vector<wchar_t> commandLineBuf(commandLine.begin(), commandLine.end());
		commandLineBuf.push_back(L'\0');	// CreateProcessW darf den Puffer veraendern

		STARTUPINFOW si = {};
		si.cb = sizeof(si);
		PROCESS_INFORMATION pi = {};

		if (CreateProcessW(exePath.data(), commandLineBuf.data(), nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi))
		{
			CloseHandle(pi.hThread);
			CloseHandle(pi.hProcess);
			bStarted = true;
		}
	}

	if (!bStarted)
	{
		const std::wstring text = Utf8ToWide(s_stRestartFailMessage.empty() ? "Please start the client again." : s_stRestartFailMessage);
		MessageBoxW(nullptr, text.c_str(), L"StarWorld 2", MB_OK | MB_ICONINFORMATION);
	}
}
