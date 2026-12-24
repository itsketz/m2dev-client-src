#pragma once
// [2d-c2] Guild symbols of other guilds come from the network: check them before they are
// stored (GuildMarkDownloader) and before a cached file is loaded as a texture (InstanceBase).

#include <cstddef>
#include <cstdint>

// JPEG/PNG/TGA structure + dimensions (GuildSymbolCheck.h), then the decoder that loads the
// texture (stb_image, CGraphicImageTexture::CreateFromSTB) must report the same format and size.
// Rejections are logged rate-limited (TraceError, at most 20 per minute).
bool GuildSymbol_CheckData(const uint8_t* c_pbyData, size_t uSize, unsigned int uGuildID, const char* c_szWhere);

// Reads the cached symbol file (at most GuildSymbolCheck::MAX_BYTES) and checks it.
// An invalid file is deleted, so it is neither loaded nor reported again.
// Returns false if the file is missing, unreadable or invalid.
bool GuildSymbol_CheckFile(const char* c_szFileName, unsigned int uGuildID);
