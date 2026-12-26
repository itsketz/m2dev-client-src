#include "StdAfx.h"
#include "AccountConnector.h"
#include "Packet.h"
#include "PythonNetworkStream.h"

// [F-05b] Wire-Groessen wie im Server (packet_structs.h, dort ebenfalls per static_assert)
static_assert(sizeof(TPacketCGAccountRegister) == 125, "TPacketCGAccountRegister: wire size (server packet_structs.h)");
static_assert(sizeof(TPacketGCAccountRegisterResult) == 9, "TPacketGCAccountRegisterResult: wire size (server packet_structs.h)");

void CAccountConnector::SetHandler(PyObject* poHandler)
{
	m_poHandler = poHandler;
}

void CAccountConnector::SetLoginInfo(const char * c_szName, const char * c_szPwd)
{
	m_strID = c_szName;
	m_strPassword = c_szPwd;
}


void CAccountConnector::ClearLoginInfo( void )
{
	m_strPassword = "";
}

bool CAccountConnector::Connect(const char * c_szAddr, int iPort, const char * c_szAccountAddr, int iAccountPort)
{
	m_strAddr = c_szAddr;
	m_iPort = iPort;
	__OfflineState_Set();
	__ClearRegisterInfo();	// [F-05b] normaler Login
	m_isRegisterWaiting = false;

	return CNetworkStream::Connect(c_szAccountAddr, iAccountPort);
}

// [F-05b] Registrierung: eigene Verbindung zur Auth (wie der Login), Daten nur bis zum Senden
bool CAccountConnector::ConnectForRegister(const char * c_szAccountAddr, int iAccountPort, const char * c_szLogin,
		const char * c_szPassword, const char * c_szEmail, const char * c_szLanguage)
{
	m_strAddr = "";
	m_iPort = 0;
	__OfflineState_Set();
	__ClearRegisterInfo();

	m_isRegister = true;
	m_strRegLogin = c_szLogin;
	m_strRegPassword = c_szPassword;
	m_strRegEmail = c_szEmail;
	m_strRegLanguage = c_szLanguage;

	return CNetworkStream::Connect(c_szAccountAddr, iAccountPort);
}

void CAccountConnector::__ClearRegisterInfo()
{
	// Passwort ueberschreiben, bevor der String freigegeben wird
	if (!m_strRegPassword.empty())
		memset(&m_strRegPassword[0], 0, m_strRegPassword.size());
	m_strRegPassword.clear();
	m_strRegLogin.clear();
	m_strRegEmail.clear();
	m_strRegLanguage.clear();
	m_isRegister = false;
}

bool CAccountConnector::__AuthState_SendRegister()
{
	TPacketCGAccountRegister kPacket{};
	kPacket.header = CG::ACCOUNT_REGISTER;
	kPacket.length = sizeof(kPacket);
	strncpy(kPacket.login, m_strRegLogin.c_str(), sizeof(kPacket.login) - 1);
	strncpy(kPacket.passwd, m_strRegPassword.c_str(), sizeof(kPacket.passwd) - 1);
	strncpy(kPacket.email, m_strRegEmail.c_str(), sizeof(kPacket.email) - 1);
	strncpy(kPacket.language, m_strRegLanguage.c_str(), sizeof(kPacket.language) - 1);

	__ClearRegisterInfo();

	const bool bSent = Send(sizeof(kPacket), &kPacket);
	memset(kPacket.passwd, 0, sizeof(kPacket.passwd));
	m_isRegisterWaiting = bSent;

	if (!bSent)
	{
		Tracen(" CAccountConnector::__AuthState_SendRegister - Send Error");
		return false;
	}
	return true;
}

bool CAccountConnector::__AuthState_RecvRegisterResult()
{
	TPacketGCAccountRegisterResult kPacket;
	if (!Recv(sizeof(kPacket), &kPacket))
		return false;

	// wie bei LOGIN_FAILURE: Auth-Verbindung sofort schliessen, dann Python
	m_isRegisterWaiting = false;
	Disconnect();

	if (m_poHandler)
		PyCallClassMemberFunc(m_poHandler, "OnRegisterResult", Py_BuildValue("(ii)", (int) kPacket.bResult, (int) kPacket.dwDeleteCode));

	return true;
}

void CAccountConnector::Disconnect()
{
	CNetworkStream::Disconnect();
	__OfflineState_Set();
}

void CAccountConnector::Process()
{
	CNetworkStream::Process();

	if (!__StateProcess())
	{
		__OfflineState_Set();
		Disconnect();
	}
}

bool CAccountConnector::__StateProcess()
{
	switch (m_eState)
	{
		case STATE_HANDSHAKE:
			return __HandshakeState_Process();
			break;
		case STATE_AUTH:
			return __AuthState_Process();
			break;
	}

	return true;
}

bool CAccountConnector::__HandshakeState_Process()
{
	if (!__AnalyzePacket(GC::PHASE, sizeof(TPacketGCPhase), &CAccountConnector::__AuthState_RecvPhase))
		return false;

	if (!__AnalyzePacket(GC::PING, sizeof(TPacketGCPing), &CAccountConnector::__AuthState_RecvPingBase))
		return false;

	if (!__AnalyzePacket(GC::KEY_CHALLENGE, sizeof(TPacketGCKeyChallenge), &CAccountConnector::__AuthState_RecvKeyChallengeBase))
		return false;

	if (!__AnalyzePacket(GC::KEY_COMPLETE, sizeof(TPacketGCKeyComplete), &CAccountConnector::__AuthState_RecvKeyCompleteBase))
		return false;

	return true;
}

bool CAccountConnector::__AuthState_Process()
{
	if (!__AnalyzePacket(0, sizeof(BYTE), &CAccountConnector::__AuthState_RecvEmpty))
		return true;

	if (!__AnalyzePacket(GC::PHASE, sizeof(TPacketGCPhase), &CAccountConnector::__AuthState_RecvPhase))
		return false;

	if (!__AnalyzePacket(GC::PING, sizeof(TPacketGCPing), &CAccountConnector::__AuthState_RecvPingBase))
		return false;

	if (!__AnalyzePacket(GC::AUTH_SUCCESS, sizeof(TPacketGCAuthSuccess), &CAccountConnector::__AuthState_RecvAuthSuccess))
		return true;

	if (!__AnalyzePacket(GC::LOGIN_FAILURE, sizeof(TPacketGCLoginFailure), &CAccountConnector::__AuthState_RecvAuthFailure))
		return true;

	if (!__AnalyzePacket(GC::ACCOUNT_REGISTER_RESULT, sizeof(TPacketGCAccountRegisterResult), &CAccountConnector::__AuthState_RecvRegisterResult))
		return true;

	if (!__AnalyzePacket(GC::KEY_CHALLENGE, sizeof(TPacketGCKeyChallenge), &CAccountConnector::__AuthState_RecvKeyChallengeBase))
		return false;

	if (!__AnalyzePacket(GC::KEY_COMPLETE, sizeof(TPacketGCKeyComplete), &CAccountConnector::__AuthState_RecvKeyCompleteBase))
		return false;

	return true;
}

bool CAccountConnector::__AuthState_RecvEmpty()
{
	BYTE byEmpty;
	Recv(sizeof(BYTE), &byEmpty);
	return true;
}

bool CAccountConnector::__AuthState_RecvPhase()
{
	TPacketGCPhase kPacketPhase;
	if (!Recv(sizeof(kPacketPhase), &kPacketPhase))
		return false;

	if (kPacketPhase.phase == PHASE_HANDSHAKE)
	{
		__HandshakeState_Set();
	}
	else if (kPacketPhase.phase == PHASE_AUTH)
	{
		// [F-05b] Registrierung statt Login (erst jetzt: Schluesseltausch fertig, Verbindung verschluesselt)
		if (m_isRegister)
		{
			if (!__AuthState_SendRegister())
				return false;
			__AuthState_Set();
			return true;
		}

		TPacketCGLogin3 LoginPacket;
		LoginPacket.header = CG::LOGIN3;
		LoginPacket.length = sizeof(LoginPacket);

		strncpy(LoginPacket.name, m_strID.c_str(), ID_MAX_NUM);
		strncpy(LoginPacket.pwd, m_strPassword.c_str(), PASS_MAX_NUM);
		LoginPacket.name[ID_MAX_NUM] = '\0';
		LoginPacket.pwd[PASS_MAX_NUM] = '\0';

		ClearLoginInfo();
		CPythonNetworkStream& rkNetStream=CPythonNetworkStream::Instance();
		rkNetStream.ClearLoginInfo();

		m_strPassword = "";

		if (!Send(sizeof(LoginPacket), &LoginPacket))
		{
			Tracen(" CAccountConnector::__AuthState_RecvPhase - SendLogin3 Error");
			return false;
		}

		__AuthState_Set();
	}

	return true;
}

// Key exchange (RecvKeyChallenge, RecvKeyComplete) and ping/pong (RecvPingPacket)
// are now handled by CNetworkStream base class. Thin wrappers in the header
// delegate __AnalyzePacket dispatch to those base methods.

bool CAccountConnector::__AuthState_RecvAuthSuccess()
{
	TPacketGCAuthSuccess kAuthSuccessPacket;
	if (!Recv(sizeof(kAuthSuccessPacket), &kAuthSuccessPacket))
		return false;

	if (!kAuthSuccessPacket.bResult)
	{
		if (m_poHandler)
			PyCallClassMemberFunc(m_poHandler, "OnLoginFailure", Py_BuildValue("(s)", "BESAMEKEY"));
	}
	else
	{
		CPythonNetworkStream & rkNet = CPythonNetworkStream::Instance();
		rkNet.SetLoginKey(kAuthSuccessPacket.dwLoginKey);
		rkNet.Connect(m_strAddr.c_str(), m_iPort);
	}

	Disconnect();
	__OfflineState_Set();

	return true;
}

bool CAccountConnector::__AuthState_RecvAuthFailure()
{
	TPacketGCLoginFailure packet_failure;
	if (!Recv(sizeof(TPacketGCLoginFailure), &packet_failure))
		return false;

	packet_failure.szStatus[sizeof(packet_failure.szStatus) - 1] = '\0'; // [2a-13] Abschluss erzwingen

	// [2b-13] Auth-Verbindung sofort selbst schliessen (vorher offen, bis der Server sie nach
	// 60 s trennte). Vor dem Python-Aufruf, damit ein dort gestarteter neuer Connect nicht
	// getroffen wird; ein erneuter Versuch baut wie bisher ueber Connect() neu auf.
	Disconnect();

	if (m_poHandler)
		PyCallClassMemberFunc(m_poHandler, "OnLoginFailure", Py_BuildValue("(s)", packet_failure.szStatus));

	return true;
}

bool CAccountConnector::__AnalyzePacket(UINT uHeader, UINT uPacketSize, bool (CAccountConnector::*pfnDispatchPacket)())
{
	uint16_t wHeader;
	if (!Peek(sizeof(wHeader), &wHeader))
		return true;

	if (wHeader != uHeader)
		return true;

	// header 0: Fuellbyte ohne Paketrahmen (__AuthState_RecvEmpty)
	if (uHeader == 0)
	{
		if (!Peek(uPacketSize))
			return true;

		return (this->*pfnDispatchPacket)();
	}

	// [2b-10] Ganzes Paket (`length`) abwarten, length >= uPacketSize pruefen, Handler mit
	// Lesegrenze ausfuehren und ungelesenen Rest verwerfen.
	bool bHandlerResult = true;
	if (!__RunFramedPacket("CAccountConnector", uPacketSize, [this, pfnDispatchPacket]() { return (this->*pfnDispatchPacket)(); }, bHandlerResult))
		return false;

	return bHandlerResult;
}

void CAccountConnector::__OfflineState_Set()
{
	__Inialize();
}

void CAccountConnector::__HandshakeState_Set()
{
	m_eState=STATE_HANDSHAKE;
}

void CAccountConnector::__AuthState_Set()
{
	m_eState=STATE_AUTH;
}

void CAccountConnector::OnConnectFailure()
{
	__ClearRegisterInfo();	// [F-05b]

	if (m_poHandler)
		PyCallClassMemberFunc(m_poHandler, "OnConnectFailure", Py_BuildValue("()"));

	__OfflineState_Set();
}

void CAccountConnector::OnConnectSuccess()
{
	m_eState = STATE_HANDSHAKE;
}

void CAccountConnector::OnRemoteDisconnect()
{
	// [F-05b] Server hat ohne Antwort getrennt (z. B. zweite Anfrage, kaputtes Paket): Python informieren
	if (m_isRegisterWaiting)
	{
		m_isRegisterWaiting = false;
		if (m_poHandler)
			PyCallClassMemberFunc(m_poHandler, "OnRegisterResult", Py_BuildValue("(ii)", -1, 0));
		__OfflineState_Set();
		return;
	}

	if (m_isWaitKey)
	{
		if (m_poHandler)
		{
			PyCallClassMemberFunc(m_poHandler, "OnExit", Py_BuildValue("()"));
			return;
		}
	}

	__OfflineState_Set();
}

void CAccountConnector::OnDisconnect()
{
	__OfflineState_Set();
}

void CAccountConnector::__Inialize()
{
	m_eState=STATE_OFFLINE;
	m_isWaitKey = FALSE;
}

CAccountConnector::CAccountConnector()
{
	m_poHandler = NULL;
	m_strAddr = "";
	m_iPort = 0;

	SetLoginInfo("", "");
	m_isRegister = false;	// [F-05b]
	m_isRegisterWaiting = false;
	SetRecvBufferSize(1024 * 128);
	SetSendBufferSize(2048);
	__Inialize();
}

CAccountConnector::~CAccountConnector()
{
	__OfflineState_Set();
}
