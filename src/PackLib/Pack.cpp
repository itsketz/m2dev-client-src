#include "Pack.h"
#include "EterLib/BufferPool.h"
#include <zstd.h>
#include <cstring>

static thread_local ZSTD_DCtx* g_zstdDCtx = nullptr;

static ZSTD_DCtx* GetThreadLocalZSTDContext()
{
	if (!g_zstdDCtx)
	{
		g_zstdDCtx = ZSTD_createDCtx();
	}
	return g_zstdDCtx;
}

void CPack::DecryptData(uint8_t* data, size_t len, const uint8_t* nonce)
{
	crypto_stream_xchacha20_xor(data, data, len, nonce, PACK_KEY.data());
}

bool CPack::Load(const std::string& path)
{
	std::error_code ec;
	m_file.map(path, ec);

	if (ec) {
		return false;
	}

	size_t file_size = m_file.size();
	if (file_size < sizeof(TPackFileHeader)) {
		return false;
	}

	memcpy(&m_header, m_file.data(), sizeof(TPackFileHeader));

	// Overflow-safe: entry_num comes from the file
	const size_t index_space = file_size - sizeof(TPackFileHeader);
	if (m_header.entry_num > index_space / sizeof(TPackFileEntry)) {
		return false;
	}

	if (m_header.data_begin > file_size) {
		return false;
	}

	m_index.resize(static_cast<size_t>(m_header.entry_num));

	// Every index entry is encrypted from keystream position 0 with the header nonce,
	// so the keystream is identical for all entries: generate it once and XOR
	// (same result as calling crypto_stream_xchacha20_xor per entry, without the
	// per-call HChaCha20 key setup).
	std::array<uint8_t, sizeof(TPackFileEntry)> keystream;
	crypto_stream_xchacha20(keystream.data(), keystream.size(), m_header.nonce, PACK_KEY.data());

	const size_t data_space = file_size - static_cast<size_t>(m_header.data_begin);

	for (size_t i = 0; i < m_index.size(); i++) {
		TPackFileEntry& entry = m_index[i];
		memcpy(&entry, m_file.data() + sizeof(TPackFileHeader) + i * sizeof(TPackFileEntry), sizeof(TPackFileEntry));

		uint8_t* entry_bytes = reinterpret_cast<uint8_t*>(&entry);
		for (size_t b = 0; b < keystream.size(); ++b)
			entry_bytes[b] ^= keystream[b];

		// file_name is used as a C string: never read past the field
		entry.file_name[sizeof(entry.file_name) - 1] = '\0';

		if (entry.offset > data_space || entry.compressed_size > data_space - entry.offset) {
			return false;
		}
	}

	sodium_memzero(keystream.data(), keystream.size());
	return true;
}

bool CPack::GetFile(const TPackFileEntry& entry, TPackFile& result)
{
	return GetFileWithPool(entry, result, nullptr);
}

bool CPack::GetFileWithPool(const TPackFileEntry& entry, TPackFile& result, CBufferPool* pPool)
{
	result.resize(entry.file_size);

	size_t offset = m_header.data_begin + entry.offset;
	ZSTD_DCtx* dctx = GetThreadLocalZSTDContext();

	switch (entry.encryption)
	{
		case 0: {
			size_t decompressed_size = ZSTD_decompressDCtx(dctx, result.data(), result.size(), m_file.data() + offset, entry.compressed_size);
			if (decompressed_size != entry.file_size) {
				return false;
			}
		} break;

		case 1: {
			std::vector<uint8_t> compressed_data;
			if (pPool) {
				compressed_data = pPool->Acquire(entry.compressed_size);
			}
			compressed_data.resize(entry.compressed_size);

			memcpy(compressed_data.data(), m_file.data() + offset, entry.compressed_size);

			DecryptData(compressed_data.data(), entry.compressed_size, entry.nonce);

			size_t decompressed_size = ZSTD_decompressDCtx(dctx, result.data(), result.size(), compressed_data.data(), compressed_data.size());

			if (pPool) {
				pPool->Release(std::move(compressed_data));
			}

			if (decompressed_size != entry.file_size) {
				return false;
			}
		} break;

		default: return false;
	}

	return true;
}
