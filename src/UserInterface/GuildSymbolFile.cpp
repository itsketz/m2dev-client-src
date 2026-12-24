#include "StdAfx.h"
#include "GuildSymbolFile.h"
#include "GuildSymbolCheck.h"

#include <stb_image.h>

#include <cstdarg>
#include <cstdio>
#include <vector>

// Same limit as CPythonNetworkStream::__ReportBadPacket: at most 20 messages per minute,
// so a guild with a bad symbol cannot flood syserr.txt.
static void GuildSymbol_Report(const char* c_szFormat, ...)
{
	constexpr DWORD REPORT_WINDOW_MS = 60000;
	constexpr DWORD REPORT_MAX_PER_WINDOW = 20;

	static DWORD s_dwWindowStart = 0;
	static DWORD s_dwReported = 0;
	static DWORD s_dwSuppressed = 0;

	const DWORD dwNow = ELTimer_GetMSec();
	if (s_dwReported == 0 || dwNow - s_dwWindowStart >= REPORT_WINDOW_MS)
	{
		if (s_dwSuppressed > 0)
			TraceError("Gildensymbol: %u weitere Meldungen unterdrueckt", s_dwSuppressed);

		s_dwWindowStart = dwNow;
		s_dwReported = 0;
		s_dwSuppressed = 0;
	}

	if (s_dwReported >= REPORT_MAX_PER_WINDOW)
	{
		++s_dwSuppressed;
		return;
	}
	++s_dwReported;

	char szBuf[512];
	va_list args;
	va_start(args, c_szFormat);
	vsnprintf(szBuf, sizeof(szBuf), c_szFormat, args);
	va_end(args);

	TraceError("%s", szBuf);
}

bool GuildSymbol_CheckData(const uint8_t* c_pbyData, size_t uSize, unsigned int uGuildID, const char* c_szWhere)
{
	GuildSymbolCheck::SInfo kInfo;
	const GuildSymbolCheck::EResult eResult = GuildSymbolCheck::Check(c_pbyData, uSize, &kInfo);
	if (eResult != GuildSymbolCheck::RESULT_OK)
	{
		GuildSymbol_Report("%s: Gildensymbol %u verworfen (%s, Format %s, %u Byte, %ux%u)", c_szWhere, uGuildID,
			GuildSymbolCheck::ResultText(eResult), GuildSymbolCheck::FormatText(kInfo.format),
			(unsigned int) uSize, kInfo.width, kInfo.height);
		return false;
	}

	// The texture is decoded by stb_image (CreateFromSTB); it must choose the decoder of the
	// same format and agree on the size. stbi_info2 only parses the header, it does not decode.
	int iExpectedType = STBI_type_unsupported;
	switch (kInfo.format)
	{
		case GuildSymbolCheck::FORMAT_JPEG:	iExpectedType = STBI_type_jpeg; break;
		case GuildSymbolCheck::FORMAT_PNG:	iExpectedType = STBI_type_png; break;
		case GuildSymbolCheck::FORMAT_TGA:	iExpectedType = STBI_type_tga; break;
		default: break;
	}

	const stbi_info_res kStb = stbi_info2_from_memory(c_pbyData, static_cast<int>(uSize));
	if (kStb.type == STBI_type_unsupported || kStb.type != iExpectedType
		|| kStb.x != static_cast<int>(GuildSymbolCheck::WIDTH) || kStb.y != static_cast<int>(GuildSymbolCheck::HEIGHT))
	{
		GuildSymbol_Report("%s: Gildensymbol %u verworfen (stb_image: Typ %d statt %d, %dx%d, %u Byte)", c_szWhere, uGuildID,
			kStb.type, iExpectedType, kStb.x, kStb.y, (unsigned int) uSize);
		return false;
	}

	return true;
}

bool GuildSymbol_CheckFile(const char* c_szFileName, unsigned int uGuildID)
{
	FILE* fp = fopen(c_szFileName, "rb");
	if (!fp)
		return false;

	// read one byte more than allowed, so an oversized file is detected without ftell
	std::vector<uint8_t> vecData(static_cast<size_t>(GuildSymbolCheck::MAX_BYTES) + 1);
	const size_t uRead = fread(vecData.data(), 1, vecData.size(), fp);
	const bool bReadError = ferror(fp) != 0;
	fclose(fp);

	if (bReadError)
		return false;

	if (GuildSymbol_CheckData(vecData.data(), uRead, uGuildID, "GuildSymbol_CheckFile"))
		return true;

	if (remove(c_szFileName) != 0)
		GuildSymbol_Report("GuildSymbol_CheckFile: %s konnte nicht geloescht werden", c_szFileName);

	return false;
}
