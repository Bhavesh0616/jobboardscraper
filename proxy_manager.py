import random

class ProxyManager:
    def __init__(self):
        self.proxies = []
        self.index = 0

    def load_from_json(self, proxy_list):
        """
        Supports two formats:
        1. String format: ["http://ip:port", "http://ip:port", ...]
        2. Dict format: [{"ip": "host", "port": "port", "username": "", "password": ""}, ...]
        """
        formatted = []

        for p in proxy_list:
            # Check if it's a string (simple proxy URL)
            if isinstance(p, str):
                # Ensure it has http:// prefix
                if not p.startswith(('http://', 'https://')):
                    proxy = f"http://{p}"
                else:
                    proxy = p
                formatted.append(proxy)
            
            # Check if it's a dictionary (old format with credentials)
            elif isinstance(p, dict):
                # Try old format with ip/port
                if "ip" in p and "port" in p:
                    if p.get("username") and p.get("password"):
                        proxy = f"http://{p['username']}:{p['password']}@{p['ip']}:{p['port']}"
                    else:
                        proxy = f"http://{p['ip']}:{p['port']}"
                    formatted.append(proxy)
                
                # Try server format
                elif "server" in p:
                    proxy = p["server"]
                    if p.get("username") and p.get("password"):
                        # Insert credentials into URL
                        parts = proxy.split('://')
                        if len(parts) == 2:
                            proxy = f"{parts[0]}://{p['username']}:{p['password']}@{parts[1]}"
                    formatted.append(proxy)
                
                else:
                    print(f"⚠️ Unknown dict format: {p}")
            
            else:
                print(f"⚠️ Unknown proxy format: {p}")

        self.proxies = formatted
        print(f"✅ Loaded {len(self.proxies)} proxies")

    def get_proxy(self):
        """Get next proxy in rotation"""
        if not self.proxies:
            return None

        proxy = self.proxies[self.index % len(self.proxies)]
        self.index += 1
        return proxy
    
    def get_random_proxy(self):
        """Get random proxy from list"""
        if not self.proxies:
            return None
        return random.choice(self.proxies)
    
    def get_proxy_count(self):
        """Return number of loaded proxies"""
        return len(self.proxies)