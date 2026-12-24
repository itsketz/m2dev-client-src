#pragma once

// [2a-13] Laengenpruefung fuer Empfangs-Handler mit variabler Paketlaenge.
//
// Alle Pakete haben den Rahmen [header:2][length:2][...]. DispatchPacket stellt sicher,
// dass 4 <= length <= 65000 gilt und `length` Byte im Empfangspuffer liegen. Die
// Funktionen hier sorgen dafuer, dass ein Handler
//   - nie mehr Byte in einen festen Puffer schreibt, als der Puffer fasst,
//   - nie ueber das Ende des eigenen Pakets hinaus liest (Unterlauf bei length < Kopf),
//   - bei einem Verstoss genau `length` Byte verbraucht, damit der Strom synchron bleibt.
//
// Die Funktionen sind Vorlagen ueber den Stromtyp (CNetworkStream bzw. Testattrappe)
// und haben keine Windows-Abhaengigkeit; Meldungen (TraceError) schreibt der Aufrufer.

#include <climits>
#include <cstddef>
#include <cstdint>

namespace PacketGuard
{
	// [2a-14] Erzwingt die Abschluss-Null in einem festen Textfeld eines empfangenen Pakets
	// (char feld[N]): das letzte Byte wird '\0'. Bei gueltigen Paketen (Server schliesst ab)
	// aendert sich nichts; ein Feld ohne Null wird auf N - 1 Zeichen gekuerzt, statt beim
	// Weiterreichen als C-Text (strlen, Py_BuildValue "s", std::string) hinter das Feld zu lesen.
	// Wire-Format unveraendert.
	template <size_t N>
	inline void TerminateField(char (&field)[N])
	{
		static_assert(N > 0, "TerminateField: leeres Feld");
		field[N - 1] = '\0';
	}

	// Feldreihe (char felder[M][N]), z. B. guild_name[PLAYER_PER_ACCOUNT][...].
	template <size_t M, size_t N>
	inline void TerminateField(char (&fields)[M][N])
	{
		for (size_t i = 0; i < M; ++i)
			TerminateField(fields[i]);
	}

	enum class EHead
	{
		OK,			// fester Kopf gelesen, rPayload = length - headSize
		SKIPPED,	// length < headSize: ganzes Paket verworfen, Handler soll true liefern
		NEED_DATA,	// Paket noch nicht vollstaendig im Puffer, nichts verbraucht
	};

#pragma pack(push, 1)
	struct TFrame
	{
		uint16_t header;
		uint16_t length;
	};
#pragma pack(pop)

	// Verwirft n Byte (n darf 0 sein).
	template <class TStream>
	inline bool Skip(TStream& rStream, size_t n)
	{
		if (n == 0)
			return true;
		return rStream.Recv(static_cast<int>(n));
	}

	// Liest den festen Kopf (headSize Byte, beginnt mit header/length) eines Pakets
	// variabler Laenge. Bei length < headSize wird das ganze Paket verworfen (SKIPPED).
	template <class TStream>
	inline EHead RecvHead(TStream& rStream, void* pHead, size_t headSize, size_t& rPayload, uint16_t& rLength)
	{
		rPayload = 0;
		rLength = 0;

		TFrame kFrame;
		if (!rStream.Peek(static_cast<int>(sizeof(kFrame)), static_cast<void*>(&kFrame)))
			return EHead::NEED_DATA;

		rLength = kFrame.length;

		// length < 4 laesst sich nicht sinnvoll ueberspringen; DispatchPacket faengt das
		// bereits ab. Hier mindestens den Rahmen verbrauchen, damit kein Endlosfall entsteht.
		const size_t uPacketSize = kFrame.length < sizeof(kFrame) ? sizeof(kFrame) : kFrame.length;
		if (!rStream.Peek(static_cast<int>(uPacketSize)))
			return EHead::NEED_DATA;

		if (kFrame.length < headSize)
		{
			Skip(rStream, uPacketSize);
			return EHead::SKIPPED;
		}

		if (!rStream.Recv(static_cast<int>(headSize), pHead))
			return EHead::NEED_DATA; // nicht erreichbar: Peek(uPacketSize) war erfolgreich

		rPayload = kFrame.length - headSize;
		return EHead::OK;
	}

	// Liest payload Byte Text in pBuf (bufSize inkl. Abschluss-Null): uebernimmt hoechstens
	// bufSize - 1 Byte, schliesst immer mit '\0' ab und verwirft den Rest.
	// rDropped = Zahl der verworfenen Byte (0 bei gueltigem Paket).
	template <class TStream>
	inline bool RecvString(TStream& rStream, size_t payload, char* pBuf, size_t bufSize, size_t& rDropped)
	{
		rDropped = 0;
		if (bufSize == 0)
			return Skip(rStream, payload);

		const size_t uCopy = payload < bufSize - 1 ? payload : bufSize - 1;
		if (uCopy > 0 && !rStream.Recv(static_cast<int>(uCopy), static_cast<void*>(pBuf)))
		{
			pBuf[0] = '\0';
			return false;
		}
		pBuf[uCopy] = '\0';

		rDropped = payload - uCopy;
		return Skip(rStream, rDropped);
	}

	// Liest n Byte aus dem Rest des Pakets (rRemaining). Liefert false, ohne etwas zu
	// verbrauchen, wenn n ueber das Paketende hinausginge.
	template <class TStream>
	inline bool RecvBounded(TStream& rStream, size_t& rRemaining, void* pDest, size_t n)
	{
		if (n > rRemaining)
			return false;
		if (n > 0 && !rStream.Recv(static_cast<int>(n), pDest))
			return false;
		rRemaining -= n;
		return true;
	}

	// Liest einen Namen mit vorangestellter Laenge (bereits gelesen: len) aus dem Rest des
	// Pakets in pBuf (bufSize inkl. Abschluss-Null). Laengere Namen werden gekuerzt, der
	// Rest des Namens verworfen. false = Name ginge ueber das Paketende (nichts verbraucht).
	template <class TStream>
	inline bool RecvCountedString(TStream& rStream, size_t& rRemaining, size_t len, char* pBuf, size_t bufSize)
	{
		if (len > rRemaining || bufSize == 0)
			return false;

		const size_t uCopy = len < bufSize - 1 ? len : bufSize - 1;
		if (!RecvBounded(rStream, rRemaining, pBuf, uCopy))
			return false;
		pBuf[uCopy] = '\0';

		const size_t uRest = len - uCopy;
		if (!Skip(rStream, uRest))
			return false;
		rRemaining -= uRest;
		return true;
	}
}
