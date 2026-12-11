#include <map>
#include <array>
#include <cstring>
#include <fstream>
#include <iostream>
#include <filesystem>

#include <zstd.h>
#include <argparse.hpp>
#include <sodium.h>

#include "PackLib/config.h"

static void EncryptData(uint8_t* data, size_t len, const uint8_t* nonce)
{
	crypto_stream_xchacha20_xor(data, data, len, nonce, PACK_KEY.data());
}

int main(int argc, char* argv[])
{
	std::setlocale(LC_ALL, "en_US.UTF-8");

	if (sodium_init() < 0) {
		std::cerr << "Failed to initialize libsodium" << std::endl;
		return EXIT_FAILURE;
	}

	argparse::ArgumentParser program("PackMaker");

	program.add_argument("--input")
		.required()
		.help("Input folder to pack");

	program.add_argument("--output")
		.default_value("")
		.help("Output path to place newly created pack file");

	try {
		program.parse_args(argc, argv);
	}
	catch (const std::exception& ex) {
		std::cerr << ex.what() << std::endl;
		std::cerr << program;
		std::exit(EXIT_FAILURE);
	}

	std::filesystem::path input = program.get<std::string>("--input"), output = program.get<std::string>("--output");

	// we just normalize it here, because if it has a trailing slash, filename() will be empty
	// otherwise it returns the last part of the path
	if (input.filename().empty()) {
		input = input.parent_path();
	}

	output /= input.filename().replace_extension(".pck");

	std::ofstream ofs(output, std::ios::binary);
	if (!ofs.is_open()) {
		std::cerr << "Failed to open output file: " << output << std::endl;
		return EXIT_FAILURE;
	}

	std::map<std::filesystem::path, TPackFileEntry> entries;

	for (auto entry : std::filesystem::recursive_directory_iterator(input)) {
		if (!entry.is_regular_file())
			continue;

		std::filesystem::path relative_path = std::filesystem::relative(entry.path(), input);

		TPackFileEntry& file_entry = entries[relative_path];
		memset(&file_entry, 0, sizeof(file_entry));
		file_entry.file_size = entry.file_size();

		constexpr std::string_view ymir_work_prefix = "ymir work/";
		std::string rp_str = relative_path.generic_string();
		if (rp_str.compare(0, ymir_work_prefix.size(), ymir_work_prefix) == 0) {
			rp_str = (std::filesystem::path("d:/ymir work/") / rp_str.substr(ymir_work_prefix.size())).generic_string();
		}

		std::transform(rp_str.begin(), rp_str.end(), rp_str.begin(), [](unsigned char c) {
			return static_cast<char>(std::tolower(c));
		});

		rp_str.copy(file_entry.file_name, sizeof(file_entry.file_name) - 1);
	}

	TPackFileHeader header;
	memset(&header, 0, sizeof(header));
	header.entry_num = entries.size();
	header.data_begin = sizeof(TPackFileHeader) + sizeof(TPackFileEntry) * entries.size();

	randombytes_buf(header.nonce, sizeof(header.nonce));

	ofs.write((const char*) &header, sizeof(header));
	ofs.seekp(header.data_begin, std::ios::beg);

	// Content deduplication: identical files inside this pack share one data block.
	// The client resolves every entry by its own offset/size/nonce, so several entries
	// may point to the same block - the pack format is unchanged.
	struct TStoredBlock
	{
		uint64_t offset;
		uint64_t compressed_size;
		uint8_t encryption;
		uint8_t nonce[PACK_NONCE_SIZE];
	};
	std::map<std::array<uint8_t, crypto_generichash_BYTES>, TStoredBlock> stored_blocks;
	size_t dedup_count = 0;
	uint64_t dedup_bytes = 0;

	uint64_t offset = 0;
	for (auto& [path, entry] : entries) {
		std::ifstream ifs(input / path, std::ios::binary);
		if (!ifs.is_open()) {
			std::cerr << "Failed to open input file: " << (input / path) << std::endl;
			return EXIT_FAILURE;
		}

		static std::vector<char> buffer;
		buffer.resize(entry.file_size);

		if (!ifs.read(buffer.data(), entry.file_size)) {
			std::cerr << "Failed to read input file: " << (input / path) << std::endl;
			return EXIT_FAILURE;
		}

		const uint8_t encryption = (path.has_extension() && path.extension() == ".py") ? 1 : 0;

		// Key = content hash + encryption flag (an encrypted block must not be reused unencrypted)
		std::array<uint8_t, crypto_generichash_BYTES> content_key{};
		{
			crypto_generichash_state hash_state;
			crypto_generichash_init(&hash_state, nullptr, 0, content_key.size());
			crypto_generichash_update(&hash_state, reinterpret_cast<const unsigned char*>(buffer.data()), buffer.size());
			crypto_generichash_update(&hash_state, &encryption, 1);
			crypto_generichash_final(&hash_state, content_key.data(), content_key.size());
		}

		if (auto found = stored_blocks.find(content_key); found != stored_blocks.end()) {
			entry.offset = found->second.offset;
			entry.compressed_size = found->second.compressed_size;
			entry.encryption = found->second.encryption;
			memcpy(entry.nonce, found->second.nonce, sizeof(entry.nonce));
			++dedup_count;
			dedup_bytes += entry.file_size;
			continue;
		}

		size_t compress_bound = ZSTD_compressBound(entry.file_size);
		static std::vector<char> compressed_buffer;
		compressed_buffer.resize(compress_bound);

		entry.compressed_size = ZSTD_compress(compressed_buffer.data(), compress_bound, buffer.data(), entry.file_size, 17);
		if(ZSTD_isError(entry.compressed_size)) {
			std::cerr << "Failed to compress input file: " << (input / path) << " error: " << ZSTD_getErrorName(entry.compressed_size) << std::endl;
			return EXIT_FAILURE;
		}

		entry.offset = offset;

		entry.encryption = encryption;
		if (encryption) {

			randombytes_buf(entry.nonce, sizeof(entry.nonce));
			EncryptData((uint8_t*)compressed_buffer.data(), entry.compressed_size, entry.nonce);
		}

		ofs.write(compressed_buffer.data(), entry.compressed_size);
		offset += entry.compressed_size;

		TStoredBlock block{};
		block.offset = entry.offset;
		block.compressed_size = entry.compressed_size;
		block.encryption = entry.encryption;
		memcpy(block.nonce, entry.nonce, sizeof(block.nonce));
		stored_blocks.emplace(content_key, block);
	}

	if (dedup_count > 0) {
		std::cout << output.filename().string() << ": " << dedup_count << " duplicate file(s) stored once (" << dedup_bytes << " bytes)" << std::endl;
	}

	ofs.seekp(sizeof(TPackFileHeader), std::ios::beg);

	for (auto& [path, entry] : entries) {
		TPackFileEntry tmp = entry;
		EncryptData((uint8_t*)&tmp, sizeof(TPackFileEntry), header.nonce);
		ofs.write((const char*)&tmp, sizeof(TPackFileEntry));
	}

	return EXIT_SUCCESS;
}
