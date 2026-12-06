import ipaddress
import socket

import aiohttp
from fastapi import HTTPException
from yarl import URL


def public_socket(address_info):
    family, socket_type, protocol, _, address = address_info
    ip = ipaddress.ip_address(address[0])

    if not ip.is_global or ip.is_multicast:
        raise OSError("File verification requires a public IP address")

    return socket.socket(family, socket_type, protocol)


async def check_verification_file(domain: str, token: str) -> None:
    url = URL.build(scheme="https", host=domain, path="/pulsetrack-verify.txt")
    expected = f"pulsetrack-verification={token}".encode("ascii")

    connector = aiohttp.TCPConnector(
        family=socket.AF_INET,
        socket_factory=public_socket,
    )
    timeout = aiohttp.ClientTimeout(total=5)

    try:
        async with aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            auto_decompress=False,
            headers={"Accept-Encoding": "identity"},
        ) as client:
            async with client.get(url, allow_redirects=False) as response:
                if response.status != 200:
                    raise HTTPException(409, "Verification file is unavailable")

                content = bytearray()
                async for chunk in response.content.iter_chunked(512):
                    content.extend(chunk)
                    if len(content) > 1024:
                        raise HTTPException(409, "Verification file is too large")

    except (aiohttp.ClientError, TimeoutError, OSError) as exc:
        raise HTTPException(503, "Could not reach the website over HTTPS") from exc

    if bytes(content).removesuffix(b"\n").removesuffix(b"\r") != expected:
        raise HTTPException(409, "Verification file content does not match")