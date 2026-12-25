#pragma once

#include "Locale_inc.h"

const char* GetLocaleName();
const char* GetLocalePath();
const char* GetLocalePathCommon();
bool IsRTL();
int StringCompareCI( LPCSTR szStringLeft, LPCSTR szStringRight, size_t sizeLength );
void LoadConfig(const char* fileName);
unsigned GetGuildLastExp(int level);
int GetSkillPower(unsigned level);

// [F-04a] Neustart des Clients nach Sprachwechsel (app.RestartClient): Anfrage merken, der
// neue Prozess wird erst nach dem Beenden gestartet (WinMain, RestartClientIfRequested).
void RequestClientRestart(const char* c_szFailMessageUtf8);
void RestartClientIfRequested();
