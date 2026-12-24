#include "StdAfx.h"
#include "Packet.h"
#include "ServerStateChecker.h"
#include "ServerStateCheckerPacket.h"

#include "EterLib/NetAddress.h"

#pragma pack(push)
#pragma pack(1)

typedef unsigned char ServerStateChecker_Header;
typedef unsigned long ServerStateChecker_Key;
typedef unsigned long ServerStateChecker_Index;
typedef unsigned char ServerStateChecker_State;

#pragma pack(pop)

CServerStateChecker::CServerStateChecker()
{
	Initialize();
}

CServerStateChecker::~CServerStateChecker()
{
	Initialize();
	m_poWnd = NULL;
}

void CServerStateChecker::Create(PyObject* poWnd)
{
	m_poWnd = poWnd;
}

void CServerStateChecker::AddChannel(UINT uServerIndex, const char* c_szAddr, UINT uPort)
{
	TChannel c;
	c.uServerIndex = uServerIndex;
	c.c_szAddr = c_szAddr;
	c.uPort = uPort;

	m_lstChannel.push_back(c);
}

void CServerStateChecker::Request()
{
	if (m_lstChannel.empty()) { 
		return; 
	}

	if (!m_kStream.Connect(m_lstChannel.begin()->c_szAddr, m_lstChannel.begin()->uPort))
	{
		for (std::list<TChannel>::const_iterator it = m_lstChannel.begin(); it != m_lstChannel.end(); ++it) {
			PyCallClassMemberFunc(m_poWnd, "NotifyChannelState", Py_BuildValue("(ii)", it->uServerIndex, 0));
		}
		return;
	}
	m_kStream.ClearRecvBuffer();
	m_kStream.SetSendBufferSize(1024);
	m_kStream.SetRecvBufferSize(1024);

	TPacketGCBlank pack;
	pack.header = CG::STATE_CHECKER;
	pack.length = sizeof(pack);
	if (!m_kStream.Send(sizeof(pack), &pack))
	{
		for (std::list<TChannel>::const_iterator it = m_lstChannel.begin(); it != m_lstChannel.end(); ++it) {
			PyCallClassMemberFunc(m_poWnd, "NotifyChannelState", Py_BuildValue("(ii)", it->uServerIndex, 0));
		}
		Initialize();
		return;
	}
}

void CServerStateChecker::Update()
{
	m_kStream.Process();

	// [2b-15] Fremde Pakete vor GC::RESPOND_CHANNELSTATUS verwerfen, die Antwort erst lesen,
	// wenn sie vollstaendig da ist, und nSize vor jeder Meldung gegen length pruefen
	// (s. ServerStateCheckerPacket.h).
	ServerStateCheckerPacket::SInfo kInfo;
	const ServerStateCheckerPacket::EResult eResult = ServerStateCheckerPacket::Process<TChannelStatus>(m_kStream, GC::RESPOND_CHANNELSTATUS,
		[this](const TChannelStatus& c_rkStatus)
		{
			for (std::list<TChannel>::const_iterator it = m_lstChannel.begin(); it != m_lstChannel.end(); ++it) {
				if (c_rkStatus.nPort == it->uPort) {
					PyCallClassMemberFunc(m_poWnd, "NotifyChannelState", Py_BuildValue("(ii)", it->uServerIndex, c_rkStatus.bStatus));
					break;
				}
			}
		}, kInfo);

	switch (eResult)
	{
		case ServerStateCheckerPacket::EResult::NEED_DATA:
			return;

		case ServerStateCheckerPacket::EResult::BAD_FRAME:
			TraceError("CServerStateChecker: header 0x%04X length %u < 4, Rahmen ungueltig, Verbindung getrennt", kInfo.wHeader, kInfo.wLength);
			break;

		case ServerStateCheckerPacket::EResult::BAD_PACKET:
			TraceError("CServerStateChecker: RESPOND_CHANNELSTATUS ungueltig (length %u, nSize %d, hoechstens %u), Paket verworfen", kInfo.wLength, kInfo.nSize, (UINT) kInfo.uMaxSize);
			break;

		case ServerStateCheckerPacket::EResult::DONE:
			break;
	}

	Initialize();
}

void CServerStateChecker::Initialize()
{
	m_lstChannel.clear();
	m_kStream.Disconnect();
}