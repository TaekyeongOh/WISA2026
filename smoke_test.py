from tools.rdap_tool import RDAPLookupTool
from tools.ptr_tool import PTRLookupTool
from tools.geoip_tool import GeoIPLookupTool

TEST_IPS = ["8.8.8.8", "1.1.1.1"]

if __name__ == "__main__":
    rdap = RDAPLookupTool()
    ptr = PTRLookupTool()
    geoip = GeoIPLookupTool()

    for ip in TEST_IPS:
        print(f"\n=== {ip} ===")
        print("RDAP :", rdap._run(ip))
        print("PTR  :", ptr._run(ip))
        print("GeoIP:", geoip._run(ip))
