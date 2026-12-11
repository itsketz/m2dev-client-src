#ifndef __INC_YMIR_ETERLIB_FILELOADERTHREAD_H__
#define __INC_YMIR_ETERLIB_FILELOADERTHREAD_H__

#include <atomic>
#include <deque>
#include <memory>
#include <mutex>
#include "PackLib/PackManager.h"

class CFileLoaderThread
{
	public:
		typedef struct SData
		{
			std::string	stFileName;
			TPackFile	File;
		} TData;

	public:
		CFileLoaderThread();
		~CFileLoaderThread();

		bool Create(void * arg);
		void Shutdown();

	public:
		void	Request(const std::string& c_rstFileName);
		bool	Fetch(std::unique_ptr<TData>& rpData);

	private:
		void	ProcessFile(const std::string& fileName);

	private:
		std::deque<std::unique_ptr<TData>>	m_pCompleteDeque;
		std::mutex				m_CompleteMutex;
		std::atomic<bool>		m_bShutdowned;
};

#endif