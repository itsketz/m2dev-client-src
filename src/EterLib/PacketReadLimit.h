#pragma once

// [2b-10] Lesegrenze je Paket.
//
// Alle Pakete haben den Rahmen [header:2][length:2][...]. Waehrend ein Handler ein Paket
// verarbeitet, darf er hoechstens `length` Byte lesen. CNetworkStream prueft jedes Peek/Recv
// gegen diese Grenze: ein Zugriff ueber das Paketende hinaus schlaegt fehl (nichts wird
// verbraucht) und wird vermerkt. Nach dem Handler verwirft RunHandler den ungelesenen Rest
// bis `length`, damit das Folgepaket immer an der richtigen Stelle beginnt.
//
// Ohne Windows-Abhaengigkeit; Meldungen (TraceError) schreibt der Aufrufer.

#include <cstddef>
#include <cstdint>

class CPacketReadLimit
{
	public:
		void Begin(size_t packetSize)
		{
			m_bActive = true;
			m_uRemaining = packetSize;
			m_uDiscarded = 0;
			m_bOverread = false;
			m_uOverreadRequest = 0;
		}

		void Reset()
		{
			m_bActive = false;
			m_uRemaining = 0;
			m_uDiscarded = 0;
			m_bOverread = false;
			m_uOverreadRequest = 0;
		}

		bool IsActive() const { return m_bActive; }
		size_t Remaining() const { return m_bActive ? m_uRemaining : 0; }
		size_t Discarded() const { return m_uDiscarded; }
		bool IsOverread() const { return m_bOverread; }
		size_t OverreadRequest() const { return m_uOverreadRequest; }

		// true = size Byte liegen innerhalb des aktuellen Pakets (oder keine Grenze aktiv).
		// false = Zugriff ginge ueber das Paketende; der erste Verstoss wird vermerkt.
		bool Allow(int size)
		{
			if (!m_bActive)
				return true;

			if (size >= 0 && static_cast<size_t>(size) <= m_uRemaining)
				return true;

			if (!m_bOverread)
			{
				m_bOverread = true;
				m_uOverreadRequest = size < 0 ? 0 : static_cast<size_t>(size);
			}
			return false;
		}

		// Nach erfolgreichem Recv: size Byte des Pakets verbraucht (vorher Allow).
		void Consume(int size)
		{
			if (m_bActive && size > 0)
				m_uRemaining -= static_cast<size_t>(size);
		}

		// Rest des Pakets wurde verworfen, ohne gelesen zu werden (z. B. vor dem Entschluesseln).
		void DiscardRest()
		{
			if (!m_bActive)
				return;
			m_uDiscarded += m_uRemaining;
			m_uRemaining = 0;
		}

	private:
		bool	m_bActive = false;
		size_t	m_uRemaining = 0;
		size_t	m_uDiscarded = 0;
		bool	m_bOverread = false;
		size_t	m_uOverreadRequest = 0;
};

namespace PacketGuard
{
	enum class ERun
	{
		HANDLED,	// Handler aufgerufen
		TOO_SHORT,	// length < minSize: Handler nicht aufgerufen, ganzes Paket verworfen
	};

	struct SRunResult
	{
		ERun	eRun = ERun::HANDLED;
		bool	bHandlerResult = true;	// Rueckgabe des Handlers (TOO_SHORT: true)
		bool	bLimitLost = false;		// Grenze im Handler aufgehoben (Clear/Disconnect/Connect): nichts verworfen
		size_t	uUnread = 0;			// vom Handler nicht gelesene und deshalb verworfene Byte
		bool	bOverread = false;		// Handler wollte ueber das Paketende lesen
		size_t	uOverreadRequest = 0;	// Groesse des ersten unzulaessigen Zugriffs
	};

	// Fuehrt einen Handler fuer das Paket am Lesezeiger aus.
	// Voraussetzung: Peek(max(length, 4)) war erfolgreich (ganzes Paket im Puffer).
	// - length < minSize: Paket (mindestens 4 Byte Rahmen) verwerfen, Handler nicht aufrufen.
	// - sonst: Lesegrenze `length` setzen, Handler aufrufen, Grenze aufheben und den Rest
	//   bis `length` verwerfen. Hat der Handler den Puffer geleert (Clear/Disconnect), bleibt
	//   der Puffer unberuehrt.
	template <class TStream, class THandler>
	inline SRunResult RunHandler(TStream& rStream, uint16_t length, size_t minSize, THandler&& fnHandler)
	{
		SRunResult kResult;

		if (length < minSize)
		{
			const int iSkip = length < 4 ? 4 : static_cast<int>(length);
			rStream.Recv(iSkip);
			kResult.eRun = ERun::TOO_SHORT;
			return kResult;
		}

		rStream.BeginPacketLimit(length);
		kResult.bHandlerResult = fnHandler();
		rStream.EndPacketLimit(kResult.bLimitLost, kResult.uUnread, kResult.bOverread, kResult.uOverreadRequest);
		return kResult;
	}

#pragma pack(push, 1)
	struct TPacketFrame
	{
		uint16_t header;
		uint16_t length;
	};
#pragma pack(pop)

	enum class EFramed
	{
		NEED_DATA,	// Rahmen oder Paket noch nicht vollstaendig im Puffer, nichts verbraucht
		BAD_FRAME,	// length < 4: Rahmen kaputt, nichts verbraucht (Aufrufer trennt)
		DONE,		// RunHandler ausgefuehrt, rResult gueltig
	};

	// Fuer Verbindungen ohne DispatchPacket (Anmeldung, Gildenzeichen): Rahmen lesen, auf das
	// ganze Paket warten, dann RunHandler.
	template <class TStream, class THandler>
	inline EFramed RunFramed(TStream& rStream, size_t minSize, THandler&& fnHandler, SRunResult& rResult, uint16_t& rHeader, uint16_t& rLength)
	{
		TPacketFrame kFrame;
		if (!rStream.Peek(static_cast<int>(sizeof(kFrame)), static_cast<void*>(&kFrame)))
			return EFramed::NEED_DATA;

		rHeader = kFrame.header;
		rLength = kFrame.length;

		if (kFrame.length < sizeof(kFrame))
			return EFramed::BAD_FRAME;

		if (!rStream.Peek(static_cast<int>(kFrame.length)))
			return EFramed::NEED_DATA;

		rResult = RunHandler(rStream, kFrame.length, minSize, fnHandler);
		return EFramed::DONE;
	}
}
