// Discord status ("Playing Curse of the Were-Rabbit Recompiled", the place and day or night from location.cpp, time
// played) through Discord's local RPC:
// - the named pipe \\.\pipe\discord-ipc-N (Discord on Windows, or a pipe bridge under Wine);
// - else its WebSocket on 127.0.0.1:6463-6472, which Vesktop / arRPC serve and which works from Wine and Proton
//   (Wine cannot reach Discord's Linux socket; the official Linux client only allows approved origins there).
// - native Linux: Discord's own socket $XDG_RUNTIME_DIR/discord-ipc-N (Flatpak and Snap clients in their subfolders),
//   which speaks the named pipe's frames, else the WebSocket.
// The application is the project's own (pc.cpp kDiscordApp) unless discord_client_id in settings.toml names another.
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#else
#include <arpa/inet.h>
#include <poll.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <cstdlib>

// the Windows calls below on POSIX: the "pipe" is Discord's Unix socket
using HANDLE = int;
using SOCKET = int;
using DWORD = uint32_t;
constexpr int INVALID_HANDLE_VALUE = -1, INVALID_SOCKET = -1;
static bool WriteFile(int fd, const void* p, uint32_t n, DWORD* done, void*) {
    ssize_t r = send(fd, p, n, MSG_NOSIGNAL);
    *done = r > 0 ? DWORD(r) : 0;
    return r >= 0;
}
static bool ReadFile(int fd, void* p, uint32_t n, DWORD* got, void*) {
    ssize_t r = recv(fd, p, n, 0);
    *got = r > 0 ? DWORD(r) : 0;
    return r >= 0;
}
static void CloseHandle(int fd) { close(fd); }
static void closesocket(int fd) { close(fd); }
static void Sleep(unsigned ms) { usleep(ms * 1000); }
static int GetCurrentProcessId() { return getpid(); }
#endif

#include <cstdint>
#include <cstring>
#include <ctime>
#include <string>
#include <thread>
#include <vector>

#include "core/log.h"
#include "pc.h"

#ifdef _WIN32
#pragma comment(lib, "ws2_32.lib")
#endif

namespace pc {

namespace {

struct Link {
    HANDLE pipe = INVALID_HANDLE_VALUE;
    SOCKET sock = INVALID_SOCKET;  // WebSocket

    bool Raw(const void* p, uint32_t n) {
        if (pipe != INVALID_HANDLE_VALUE) {
            DWORD done = 0;
            return WriteFile(pipe, p, n, &done, nullptr) && done == n;
        }
#ifdef _WIN32
        return send(sock, static_cast<const char*>(p), int(n), 0) == int(n);
#else
        return send(sock, p, n, MSG_NOSIGNAL) == ssize_t(n);
#endif
    }
    bool Read(void* p, uint32_t n) {
        auto* b = static_cast<char*>(p);
        while (n) {
            DWORD got = 0;
            if (pipe != INVALID_HANDLE_VALUE) {
                if (!ReadFile(pipe, b, n, &got, nullptr) || !got) return false;
            } else {
                int r = recv(sock, b, int(n), 0);
                if (r <= 0) return false;
                got = DWORD(r);
            }
            b += got;
            n -= got;
        }
        return true;
    }
    // 1: a message is waiting (or the link closed: Receive tells), 0: none within ms, -1: the link is broken
    int Wait(int ms) {
#ifdef _WIN32
        if (pipe != INVALID_HANDLE_VALUE) {
            DWORD avail = 0;
            if (!PeekNamedPipe(pipe, nullptr, 0, nullptr, &avail, nullptr)) return -1;
            if (avail) return 1;
            Sleep(DWORD(ms));
            return 0;
        }
        fd_set set;
        FD_ZERO(&set);
        FD_SET(sock, &set);
        timeval tv{ms / 1000, (ms % 1000) * 1000};
        int r = select(0, &set, nullptr, nullptr, &tv);
        return r < 0 ? -1 : r > 0;
#else
        pollfd p{pipe != INVALID_HANDLE_VALUE ? pipe : sock, POLLIN, 0};
        int r = poll(&p, 1, ms);
        return r < 0 ? -1 : r > 0;
#endif
    }
    void Close() {
        if (pipe != INVALID_HANDLE_VALUE) CloseHandle(pipe);
        if (sock != INVALID_SOCKET) closesocket(sock);
        pipe = INVALID_HANDLE_VALUE;
        sock = INVALID_SOCKET;
    }

    // a message: on the pipe a frame of opcode, length, JSON; on the WebSocket a masked text frame
    bool Send(uint32_t op, const std::string& json) {
        if (pipe != INVALID_HANDLE_VALUE) {
            uint32_t head[2] = {op, uint32_t(json.size())};
            return Raw(head, 8) && Raw(json.data(), uint32_t(json.size()));
        }
        std::vector<uint8_t> f = {0x81};
        size_t n = json.size();
        if (n < 126) {
            f.push_back(uint8_t(0x80 | n));
        } else {
            f.push_back(0x80 | 126);
            f.push_back(uint8_t(n >> 8));
            f.push_back(uint8_t(n));
        }
        const uint8_t mask[4] = {0x12, 0x34, 0x56, 0x78};
        f.insert(f.end(), mask, mask + 4);
        for (size_t i = 0; i < n; i++) f.push_back(uint8_t(json[i]) ^ mask[i % 4]);
        return Raw(f.data(), uint32_t(f.size()));
    }
    // one message, its content dropped
    bool Receive() {
        if (pipe != INVALID_HANDLE_VALUE) {
            uint32_t head[2];
            if (!Read(head, 8) || head[1] > 65536) return false;
            std::vector<char> body(head[1]);
            return !head[1] || Read(body.data(), head[1]);
        }
        uint8_t h[2];
        if (!Read(h, 2)) return false;
        uint64_t n = h[1] & 0x7F;
        if (n == 126) {
            uint8_t e[2];
            if (!Read(e, 2)) return false;
            n = uint64_t(e[0]) << 8 | e[1];
        } else if (n == 127) {
            uint8_t e[8];
            if (!Read(e, 8)) return false;
            n = 0;
            for (uint8_t b : e) n = n << 8 | b;
        }
        if (n > 65536 || (h[0] & 0x0F) == 8) return false;  // too big, or close
        std::vector<char> body(size_t(n) + 1);
        return !n || Read(body.data(), uint32_t(n));
    }
};

bool ConnectSocket(Link& l, const std::string& id) {
    for (int port = 6463; port <= 6472; port++) {
#ifdef _WIN32
        SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
#else
        SOCKET s = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, IPPROTO_TCP);  // not passed on to a relaunch
#endif
        if (s == INVALID_SOCKET) return false;
        sockaddr_in a{};
        a.sin_family = AF_INET;
        a.sin_port = htons(uint16_t(port));
        a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        if (connect(s, reinterpret_cast<sockaddr*>(&a), sizeof(a)) != 0) {
            closesocket(s);
            continue;
        }
        l.sock = s;
        std::string req = "GET /?v=1&client_id=" + id + "&encoding=json HTTP/1.1\r\nHost: 127.0.0.1:" +
                          std::to_string(port) +
                          "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                          "Sec-WebSocket-Version: 13\r\nOrigin: https://discord.com\r\n\r\n";
        std::string reply;
        char c;
        if (l.Raw(req.data(), uint32_t(req.size())))
            while (reply.size() < 4096 && reply.find("\r\n\r\n") == std::string::npos && l.Read(&c, 1)) reply += c;
        if (reply.find(" 101 ") != std::string::npos) return true;
        LOGI("discord: port %d refused the WebSocket: %s", port, reply.substr(0, reply.find('\r')).c_str());
        l.Close();
    }
    return false;
}

bool Connect(Link& l, const std::string& id) {
#ifndef _WIN32
    std::string base = "/tmp";
    for (const char* v : {"XDG_RUNTIME_DIR", "TMPDIR"})
        if (const char* d = std::getenv(v); d && *d) {
            base = d;
            break;
        }
    for (const char* sub : {"", "/app/com.discordapp.Discord", "/snap.discord", "/.flatpak/dev.vencord.Vesktop/xdg-run"})
        for (int i = 0; i < 10; i++) {
            sockaddr_un a{};
            a.sun_family = AF_UNIX;
            std::snprintf(a.sun_path, sizeof(a.sun_path), "%s%s/discord-ipc-%d", base.c_str(), sub, i);
            int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
            if (fd < 0) return false;
            if (connect(fd, reinterpret_cast<sockaddr*>(&a), sizeof(a)) == 0) {
                l.pipe = fd;
                return l.Send(0, "{\"v\":1,\"client_id\":\"" + id + "\"}");
            }
            close(fd);
        }
    return ConnectSocket(l, id);
#else
    for (int i = 0; i < 10; i++) {
        std::string name = "\\\\.\\pipe\\discord-ipc-" + std::to_string(i);
        l.pipe = CreateFileA(name.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, 0, nullptr);
        if (l.pipe != INVALID_HANDLE_VALUE) return l.Send(0, "{\"v\":1,\"client_id\":\"" + id + "\"}");
    }
    return ConnectSocket(l, id);
#endif
}

// what the status shows: the place on the second line and day or night on the third ("Town Center", "Night"), or
// "In the menus"; the game's name is the first line Discord writes itself
std::string Activity(int64_t start, std::string& shown) {
    std::string place, time;
    if (!Location(place, time)) place = "In the menus";
    else if (place.empty()) place = "Playing";
    shown = place + "|" + time;  // place and time are the fixed names in location.cpp: nothing to escape
    return "{\"cmd\":\"SET_ACTIVITY\",\"nonce\":\"1\",\"args\":{\"pid\":" + std::to_string(GetCurrentProcessId()) +
           ",\"activity\":{\"details\":\"" + place + "\"," + (time.empty() ? "" : "\"state\":\"" + time + "\",") +
           "\"timestamps\":{\"start\":" + std::to_string(start) + "},"
           "\"assets\":{\"large_image\":\"logo\",\"large_text\":\"Curse of the Were-Rabbit Recompiled\"}}}}";
}

void Run(std::string id, int64_t start) {
#ifdef _WIN32
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
    bool logged = false;
    for (;;) {
        Link l;
        if (Connect(l, id) && l.Receive()) {  // READY
            LOGI("discord: connected through %s", l.pipe != INVALID_HANDLE_VALUE ? "IPC" : "WebSocket");
            std::string shown;
            if (l.Send(1, Activity(start, shown)) && l.Receive()) {
                LOGR("discord: status set");
                // the status lasts while the link stays open; it is sent again when the place changes, and Discord's
                // replies are read as they come
                for (;;) {
                    std::string now;
                    std::string activity = Activity(start, now);
                    if (now != shown) {
                        if (!l.Send(1, activity)) break;
                        LOGI("discord: status %s", now.c_str());
                        shown = now;
                    }
                    int ready = l.Wait(1000);
                    if (ready < 0 || (ready > 0 && !l.Receive())) break;
                }
            }
            logged = false;
        } else if (!logged) {
            LOGI("discord: not running or not reachable, retrying every 30 s");
            logged = true;
        }
        l.Close();
        Sleep(30000);
    }
}

}  // namespace

void StartDiscord(const std::string& client_id) {
    if (client_id.empty() || !Get().discord) return;
    std::thread(Run, client_id, int64_t(std::time(nullptr))).detach();
}

}  // namespace pc
