#include "StdAfx.h"
#include "EterBase/Stl.h"
#include "PackLib/PackManager.h"
#include "FileLoaderThread.h"
#include "ResourceManager.h"
#include "GameThreadPool.h"

CFileLoaderThread::CFileLoaderThread() : m_bShutdowned(false)
{
}

CFileLoaderThread::~CFileLoaderThread()
{
	Shutdown();
}

bool CFileLoaderThread::Create(void * arg)
{
	// Modern implementation doesn't need explicit thread creation
	// The global CGameThreadPool handles threading
	m_bShutdowned = false;
	return true;
}

void CFileLoaderThread::Shutdown()
{
	m_bShutdowned = true;

	// Clear any pending completed items
	{
		std::lock_guard<std::mutex> lock(m_CompleteMutex);
		m_pCompleteDeque.clear();
	}
}

void CFileLoaderThread::Request(const std::string& c_rstFileName)
{
	if (m_bShutdowned)
		return;

	// Enqueue file loading to the global thread pool
	CGameThreadPool* pThreadPool = CGameThreadPool::InstancePtr();
	if (pThreadPool)
	{
		pThreadPool->Enqueue([this, c_rstFileName]()
		{
			ProcessFile(c_rstFileName);
		});
	}
	else
	{
		// Fallback to synchronous loading if thread pool not available
		ProcessFile(c_rstFileName);
	}
}

bool CFileLoaderThread::Fetch(std::unique_ptr<TData>& rpData)
{
	std::lock_guard<std::mutex> lock(m_CompleteMutex);

	if (m_pCompleteDeque.empty())
		return false;

	rpData = std::move(m_pCompleteDeque.front());
	m_pCompleteDeque.pop_front();

	return true;
}

void CFileLoaderThread::ProcessFile(const std::string& fileName)
{
	if (m_bShutdowned)
		return;

	auto pData = std::make_unique<TData>();
	pData->stFileName = fileName;

	CPackManager::instance().GetFile(pData->stFileName, pData->File);

	// Add to completed queue (unless Shutdown() ran meanwhile - it has already
	// wiped the queue, so an item pushed now would never be fetched or freed)
	{
		std::lock_guard<std::mutex> lock(m_CompleteMutex);
		if (m_bShutdowned)
			return; // pData is released by unique_ptr
		m_pCompleteDeque.push_back(std::move(pData));
	}

	Sleep(g_iLoadingDelayTime);
}
