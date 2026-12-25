"""Read-only dual-SIM status check. Do not save subscriber IDs, cell IDs, or full radio logs."""
import re,subprocess
def read(cmd):
    return subprocess.check_output(['adb','shell',cmd],encoding='utf8',errors='replace',timeout=15).strip()
def val(s,key):
    m=re.search(r'\b'+key+r'=([A-Za-z0-9_]+)',s)
    return m[1] if m else '?'
def report():
    print(read("date; getprop gsm.sim.state; getprop gsm.network.type"))
    data=read("dumpsys telephony.registry | grep -E 'Phone Id=|mServiceState=|mPhysicalChannelConfigs=|mDataConnectionState=|mTelephonyDisplayInfo='")
    for i,slot in re.findall(r'Phone Id=(\d+)(.*?)(?=Phone Id=|$)',data,re.S):
        ps=re.search(r'domain=PS transportType=WWAN[^\n]*',slot)
        if not ps:continue
        print('SIM'+str(int(i)+1),'dataState',val(slot,'mDataConnectionState'),'PS',val(ps[0],'accessNetworkTechnology'),
              'CA',val(ps[0],'isUsingCarrierAggregation'),'Flyme5GA',val(slot,'mIsNrCa'),'Android',val(slot,'overrideNetwork'))
        for pc in re.findall(r'\{mConnectionStatus=[^}]+\}',slot):
            print(' ',val(pc,'mConnectionStatus'),val(pc,'mNetworkType'),'band',val(pc,'mBand'),'DL_KHz',val(pc,'mCellBandwidthDownlinkKhz'))
    logs=read("su -c 'cat /data/adb/lspd/log/modules*' | grep 'ManetNR ' | tail -160")
    current={}
    for row in logs.splitlines():
        msg=row.split('ManetNR ')[-1]
        if msg.startswith('loaded '):current.clear()
        if not re.match(r'(SIM[12] |stock/|error/|loaded |tracker )',msg):continue
        field=' '.join(msg.split()[:2]) if msg.startswith('SIM') else msg.split()[0]
        current[field]=row[13:25]+' '+msg
    for k in sorted(current):print(current[k])
if __name__=='__main__':report()


