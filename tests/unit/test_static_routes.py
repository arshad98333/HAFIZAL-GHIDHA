import json
import xml.etree.ElementTree as ET
from pathlib import Path


def test_only_known_pages_rewrite_to_the_app_shell():
    public = Path("frontend/public")
    config = json.loads((public / "staticwebapp.config.json").read_text())
    assert "navigationFallback" not in config
    assert "404" not in config.get("responseOverrides", {})
    routes = {r["route"]: r for r in config["routes"]}
    # Azure treats trailing-slash variants as the same route at deployment.
    assert len({route.rstrip("/") for route in routes}) == len(config["routes"])
    assert not any("*" in route for route in routes)
    for path in ("/simulation", "/ask", "/cases", "/liveops", "/workspaces", "/architecture", "/auth/callback"):
        assert routes[path]["rewrite"] == "/index.html"
    for path in ("/cases", "/workspaces", "/auth/callback"):
        assert routes[path]["headers"]["X-Robots-Tag"] == "noindex, nofollow"
    assert routes["/index.html"]["headers"]["Cache-Control"] == "no-cache"
    sitemap = ET.parse(public / "sitemap.xml")
    urls = [node.text for node in sitemap.findall(".//{*}loc")]
    assert "https://gidha.arshadify.online/architecture" in urls
    assert all(url.startswith("https://gidha.arshadify.online/") for url in urls)
    assert "Sitemap: https://gidha.arshadify.online/sitemap.xml" in (public / "robots.txt").read_text()
