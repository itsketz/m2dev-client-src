#pragma once

// [2b-15] Auswertung von GC::RESPOND_CHANNELSTATUS fuer CServerStateChecker.
//
// Aufbau laut Server (srv-src:src/game/input_db.cpp, CInputDB::RespondChannelStatus):
//   [header:2][length:2][nSize:int32][TChannelStatus * nSize][bSuccess:1]
//   length = 4 + 4 + sizeof(TChannelStatus) * nSize + 1
//
// - Fremde Pakete vor der Antwort werden erst verworfen, wenn sie vollstaendig da sind.
// - Die Antwort wird erst gelesen, wenn das ganze Paket im Puffer liegt (vorher wurde der Kopf
//   schon verbraucht und der Rest bei geteilter Ankunft falsch gelesen).
// - nSize wird vor jeder Meldung gegen length geprueft (0 <= nSize <= (length - 8) / Eintrag).
//   Ein ungueltiges Paket liefert keine einzige Kanalmeldung.
// - Lesen ueber das Paketende ist zusaetzlich durch die Lesegrenze aus PacketReadLimit.h
//   ausgeschlossen; ungelesene Rest-Byte (bSuccess) werden verworfen.
//
// Vorlage ueber Strom-, Eintrags- und Meldetyp, ohne Windows-/Python-Abhaengigkeit.

#include <cstddef>
#include <cstdint>

#include "EterLib/PacketReadLimit.h"

namespace ServerStateCheckerPacket
{
	enum class EResult
	{
		NEED_DATA,	// noch nicht genug Daten, nichts von der Antwort verbraucht
		DONE,		// Antwort gueltig und ausgewertet
		BAD_FRAME,	// length < 4: Rahmen kaputt, Strom nicht mehr synchron
		BAD_PACKET,	// Antwort zu kurz oder nSize passt nicht zu length: keine Meldung
	};

	struct SInfo
	{
		uint16_t	wHeader = 0;
		uint16_t	wLength = 0;
		int32_t		nSize = 0;		// gelesene Eintragszahl (BAD_PACKET: der gemeldete Wert)
		size_t		uMaxSize = 0;	// laut length hoechstens moegliche Eintragszahl
	};

	template <class TChannelStatus, class TStream, class FnNotify>
	inline EResult Process(TStream& rStream, uint16_t wRespondHeader, FnNotify&& fnNotify, SInfo& rInfo)
	{
		constexpr size_t HEAD_SIZE = sizeof(PacketGuard::TPacketFrame) + sizeof(int32_t);

		while (true)
		{
			PacketGuard::TPacketFrame kFrame;
			if (!rStream.Peek(static_cast<int>(sizeof(kFrame)), static_cast<void*>(&kFrame)))
				return EResult::NEED_DATA;

			rInfo.wHeader = kFrame.header;
			rInfo.wLength = kFrame.length;

			if (kFrame.length < sizeof(kFrame))
				return EResult::BAD_FRAME;

			if (!rStream.Peek(static_cast<int>(kFrame.length)))
				return EResult::NEED_DATA;

			if (kFrame.header == wRespondHeader)
				break;

			// Fremdes Paket (vollstaendig im Puffer): verwerfen
			rStream.Recv(static_cast<int>(kFrame.length));
		}

		bool bValid = false;
		auto fnHandler = [&rStream, &rInfo, &fnNotify, &bValid]() -> bool
		{
			if (!rStream.Recv(static_cast<int>(sizeof(PacketGuard::TPacketFrame))))
				return false;

			int32_t nSize = 0;
			if (!rStream.Recv(static_cast<int>(sizeof(nSize)), static_cast<void*>(&nSize)))
				return false;

			rInfo.nSize = nSize;
			rInfo.uMaxSize = (rInfo.wLength - HEAD_SIZE) / sizeof(TChannelStatus);
			if (nSize < 0 || static_cast<size_t>(nSize) > rInfo.uMaxSize)
				return false;

			for (int32_t i = 0; i < nSize; ++i)
			{
				TChannelStatus kStatus;
				if (!rStream.Recv(static_cast<int>(sizeof(kStatus)), static_cast<void*>(&kStatus)))
					return false; // nicht erreichbar: nSize ist gegen length geprueft
				fnNotify(kStatus);
			}

			bValid = true;
			return true;
		};

		PacketGuard::SRunResult kResult;
		uint16_t wHeader = 0;
		uint16_t wLength = 0;
		switch (PacketGuard::RunFramed(rStream, HEAD_SIZE, fnHandler, kResult, wHeader, wLength))
		{
			case PacketGuard::EFramed::NEED_DATA:
				return EResult::NEED_DATA; // nicht erreichbar: Paket ist vollstaendig
			case PacketGuard::EFramed::BAD_FRAME:
				return EResult::BAD_FRAME; // nicht erreichbar: oben geprueft
			case PacketGuard::EFramed::DONE:
				break;
		}

		if (kResult.eRun != PacketGuard::ERun::HANDLED || !bValid)
			return EResult::BAD_PACKET;

		return EResult::DONE;
	}
}
