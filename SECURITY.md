# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| v0.1.x  | :white_check_mark: |

## Reporting a Vulnerability

We take the security of LyricalWallpaper seriously. If you discover a security vulnerability, please report it privately:

- **Email**: security@lyrical-wallpaper.org
- **Process**: Please do not disclose security issues publicly until our maintainers have addressed them. We aim to acknowledge reports within 48 hours and provide a coordinated patch release.

## Security Architecture & Best Practices

1. **Local-Only Daemon Binding**:
   - The `lyrical-wallpaperd` daemon binds exclusively to loopback (`127.0.0.1`), ensuring zero exposure to external network interfaces.
2. **Authenticated WebSocket & REST API**:
   - All client-daemon communication requires a cryptographically secure bearer token generated at startup and stored with strict file permissions (`0o600`) in `~/.local/state/lyricwall/runtime.ini` or `~/.cache/lyricwall/runtime.ini`.
3. **Safe File Handling**:
   - Wallpaper and privacy image uploads are strictly validated using Pillow (`Image.open().verify()`) and written atomically via temporary files to prevent path traversal or malformed file injection attacks.
