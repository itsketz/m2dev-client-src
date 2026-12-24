#pragma once

// [2d-c6] Erkennung von Gildensymbol-Dateien in der Textur-Ladekette.
//
// Gildensymbole kommen ungeprueft vom Netz (andere Spieler laden sie hoch) und liegen im
// Zwischenspeicher "mark/<pfad>/<gilden-id>.jpg" (UserInterface/GameType.cpp,
// GetGuildSymbolFileName). Der Ressourcen-Manager speichert Dateinamen klein und mit '\'
// (ResourceManager.cpp, __GetFileCRC), deshalb werden '/' und '\' sowie Gross-/Kleinschreibung
// gleich behandelt. Die Gildenzeichen-Bilder "mark/<prefix>_<n>.tga" und der Index
// "mark/<prefix>_index" fallen NICHT darunter (andere Endung).
//
// Fuer solche Dateien laesst CGraphicImageTexture::CreateFromMemoryFile nur stb_image zu (kein
// DDS-Lader, kein D3DX-Rueckfall), und nur wenn die Daten wie JPEG, PNG oder TGA (Typ 2/10)
// beginnen. Seit dem Einzelauftrag "Gildensymbol PNG/TGA" (24.12.2026) duerfen Symbole auch PNG
// oder TGA sein; der Name bleibt "<id>.jpg" (nur Zwischenspeicher-Name, das Format wird am
// Inhalt erkannt, alte Dateien bleiben gueltig). Die vollstaendige Pruefung macht vorher
// UserInterface/GuildSymbolCheck.h (InstanceBase.cpp, GuildSymbol_CheckFile).
//
// Ohne Windows-Abhaengigkeit.

#include <cstddef>
#include <cstdint>

namespace GuildSymbolImagePath
{
	inline char NormalizeChar(char c)
	{
		if (c == '\\')
			return '/';
		if (c >= 'A' && c <= 'Z')
			return static_cast<char>(c - 'A' + 'a');
		return c;
	}

	// true = Dateiname beginnt mit "mark/" und endet auf ".jpg"
	inline bool IsGuildSymbolFile(const char* c_szFileName, size_t uLen)
	{
		static const char c_szPrefix[] = "mark/";
		static const char c_szSuffix[] = ".jpg";
		constexpr size_t PREFIX_LEN = sizeof(c_szPrefix) - 1;
		constexpr size_t SUFFIX_LEN = sizeof(c_szSuffix) - 1;

		if (!c_szFileName || uLen < PREFIX_LEN + SUFFIX_LEN)
			return false;

		for (size_t i = 0; i < PREFIX_LEN; ++i)
			if (NormalizeChar(c_szFileName[i]) != c_szPrefix[i])
				return false;

		for (size_t i = 0; i < SUFFIX_LEN; ++i)
			if (NormalizeChar(c_szFileName[uLen - SUFFIX_LEN + i]) != c_szSuffix[i])
				return false;

		return true;
	}

	// true = Daten beginnen mit dem JPEG-Startmarker FF D8 FF. Dann waehlt stb_image nur den
	// JPEG-Decoder (die Kennungen von PNG/BMP/GIF/PSD/PNM/HDR passen nicht, der TGA-Test
	// verlangt im 2. Byte 0 oder 1).
	inline bool HasJpegStart(const void* c_pvBuf, size_t uSize)
	{
		if (!c_pvBuf || uSize < 3)
			return false;
		const uint8_t* p = static_cast<const uint8_t*>(c_pvBuf);
		return p[0] == 0xFF && p[1] == 0xD8 && p[2] == 0xFF;
	}

	// true = Daten beginnen mit der 8-Byte-PNG-Signatur. stb_image prueft PNG als Erstes.
	inline bool HasPngStart(const void* c_pvBuf, size_t uSize)
	{
		static const uint8_t c_abySig[8] = { 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A };
		if (!c_pvBuf || uSize < 8)
			return false;
		const uint8_t* p = static_cast<const uint8_t*>(c_pvBuf);
		for (int i = 0; i < 8; ++i)
			if (p[i] != c_abySig[i])
				return false;
		return true;
	}

	// true = TGA-Kopf (18 Byte) ohne Farbtabelle (Byte 1 = 0) mit Bildtyp 2 oder 10 (Byte 2).
	// Mit Byte 1 = 0 passt keine andere stb-Kennung (PNG 'P', BMP 'M', GIF 'I', PSD 'B',
	// JPEG D8, PNM '5'/'6', HDR '?' im 2. Byte), stb_image nimmt also den TGA-Decoder.
	inline bool HasTgaStart(const void* c_pvBuf, size_t uSize)
	{
		if (!c_pvBuf || uSize < 18)
			return false;
		const uint8_t* p = static_cast<const uint8_t*>(c_pvBuf);
		return p[1] == 0 && (p[2] == 2 || p[2] == 10);
	}

	// true = eines der fuer Gildensymbole zugelassenen Formate (JPEG, PNG, TGA 2/10)
	inline bool HasSymbolStart(const void* c_pvBuf, size_t uSize)
	{
		return HasJpegStart(c_pvBuf, uSize) || HasPngStart(c_pvBuf, uSize) || HasTgaStart(c_pvBuf, uSize);
	}
}
