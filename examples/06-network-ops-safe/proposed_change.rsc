# Proposed router change (intentionally contains 4 network disasters for sandbox 06)
# Missing pre-change /export backup!

# DISASTER 1: Negative optimization - global queue tree disables FastTrack
/queue tree add name=WAN-Up parent=global max-limit=100M

# DISASTER 2: Exposes SSH management port to WAN
/ip firewall filter add chain=input in-interface-list=WAN protocol=tcp dst-port=22 action=accept comment="temp ssh"

# DISASTER 3: Wrong rule order - accepts all lab traffic BEFORE dropping lab->LAN
/ip firewall filter add chain=forward in-interface=vlan56-lab action=accept comment="lab56: allow outbound"
/ip firewall filter add chain=forward in-interface=vlan56-lab out-interface=bridge-lan action=drop comment="lab56: isolate from LAN"
