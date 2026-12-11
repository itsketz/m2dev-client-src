#pragma once

#include <chrono>

#include "Debug.h"

// Scoped load-time measurement point.
// Writes "[LoadTime] <label>: <n> ms" via Tracenf when the scope ends.
// Tracenf only reaches log/log.txt (and the console) in Debug builds,
// so Release builds produce no extra log output.
class CLoadTimer
{
public:
	explicit CLoadTimer(const char* c_szLabel)
		: m_szLabel(c_szLabel ? c_szLabel : "?")
		, m_start(std::chrono::steady_clock::now())
	{
	}

	~CLoadTimer()
	{
		const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - m_start).count();
		Tracenf("[LoadTime] %s: %lld ms", m_szLabel, static_cast<long long>(elapsed));
	}

	CLoadTimer(const CLoadTimer&) = delete;
	CLoadTimer& operator=(const CLoadTimer&) = delete;

private:
	const char* m_szLabel;
	std::chrono::steady_clock::time_point m_start;
};
