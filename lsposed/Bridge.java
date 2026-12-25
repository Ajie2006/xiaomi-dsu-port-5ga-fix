package dev.manet.unicomnr;

import java.util.*;
import java.lang.reflect.Array;
import de.robv.android.xposed.*;
import de.robv.android.xposed.callbacks.XC_LoadPackage.LoadPackageParam;
import static de.robv.android.xposed.XposedHelpers.*;

/** For manet + Flyme Android 16. Does not issue modem commands. */
public final class Bridge implements IXposedHookLoadPackage {
    private static final String TAG="ManetNR ", TEL="com.android.internal.telephony.";
    private static final String MZ="com.meizu.internal.telephony.MzServiceStateTracker";
    private static final Map<String,String> prev=new HashMap<>();
    static synchronized void note(String key,String value) {
        if(!value.equals(prev.put(key,value))) XposedBridge.log(TAG+key+" "+value);
    }
    private static void warn(String key,Throwable t) {
        note("error/"+key,t.getClass().getSimpleName());
    }
    private static int num(Object o,String m) {return (Integer)callMethod(o,m);}
    private static boolean yes(Object o,String m) {return (Boolean)callMethod(o,m);}
    private static boolean slot(int id) {return id==0 || id==1;}
    private static String key(int id,String label) {return "SIM"+(id+1)+" "+label;}
    private static Object ps(Object ss) {return callMethod(ss,"getNetworkRegistrationInfo",2,1);}
    private static boolean ready(Object n) {
        return n!=null && num(n,"getDomain")==2 && num(n,"getTransportType")==1 && yes(n,"isRegistered");
    }
    private static volatile boolean attached;
    private static Class<?> builder;
    private static final int RAT=1,REG=2,CREATE=3,FLY=4,DISPLAY=5,CHANNEL=6,NOTIFY=7,REFRESH=8,ICON_CHANGED=9;
    private static final class Hook extends XC_MethodHook {
        final int what;
        Hook(int event) {what=event;}
        @Override protected void beforeHookedMethod(MethodHookParam h) {
            try {
                if(what==NOTIFY) {
                    Object phone=h.args[0];
                    Object tr=callMethod(phone,"getServiceStateTracker");
                    List<?> data=(List<?>)h.args[1];
                    if(tr!=null && data!=null) h.args[1]=channels(tr,getObjectField(tr,"mSS"),data);
                } else if(what==CHANNEL) {
                    Object ril=getObjectField(h.thisObject,"mRil");
                    int id=(Integer)getObjectField(ril,"mPhoneId");
                    if(!slot(id))return;
                    StringBuilder sb=new StringBuilder();
                    for(Object entry:(Object[])h.args[1]) {
                        sb.append(" rat=").append(getIntField(entry,"rat")).append(" dlKHz=")
                          .append(getIntField(entry,"cellBandwidthDownlinkKhz"));
                    }
                    note(key(id,"HAL"),sb.length()==0?"empty":sb.toString());
                }
            } catch(Throwable t) {warn("before"+what,t);}
        }
        @Override protected void afterHookedMethod(MethodHookParam h) {
            if(h.hasThrowable()) return;
            try {
                switch(what) {
                    case RAT:
                        if(Rules.token((Integer)h.args[0]) && (Integer)h.getResult()==0) h.setResult(20);
                        break;
                    case REG: {
                        Object n=h.getResult();
                        if(n==null || h.args[2]==null || (Integer)h.args[1]!=1) return;
                        int id=num(h.thisObject,"getSlotIndex");
                        if(!slot(id))return;
                        int raw=getIntField(h.args[2],"rat");
                        if(Rules.token(raw) && yes(n,"isRegistered")) {
                            int old=num(n,"getAccessNetworkTechnology");
                            if(old==0 || old==20) {
                                if(old==0)callMethod(n,"setAccessNetworkTechnology",20);
                                if((Integer)h.args[0]==2) callMethod(n,"setIsUsingCarrierAggregation",true);
                            }
                        }
                        if((Integer)h.args[0]==2)
                            note(key(id,"PS"),"raw="+raw+" tech="+num(n,"getAccessNetworkTechnology")+" ca="+yes(n,"isUsingCarrierAggregation"));
                        break;
                    }
                    case CREATE: {
                        if(attached || h.thisObject==null)return;
                        Class<?> type=h.thisObject.getClass();
                        while(type!=null && !MZ.equals(type.getName()))type=type.getSuperclass();
                        if(type!=null) attach(type);
                        break;
                    }
                    case FLY: {
                        Object tr=h.thisObject, ss=h.args[0];
                        int id=num(tr,"getPhoneId");
                        if(ss==null || !slot(id))return;
                        boolean active=advanced(tr,ss,id);
                        callMethod(ss,"setNrCaState",active);
                        break;
                    }
                    case ICON_CHANGED: {
                        // An icon-only QTI change need not change the Android registration object.
                        final Object tr=h.thisObject;
                        final Object phone=getObjectField(tr,"mPhone");
                        Object dic=callMethod(phone,"getDisplayInfoController");
                        if(dic==null)return;
                        final Object ctrl=getObjectField(dic,"mNetworkTypeController");
                        if(ctrl==null)return;
                        Object handler=callMethod(ctrl,"getHandler");
                        if(handler!=null)callMethod(handler,"post",new Runnable() {
                            public void run() {
                                try {
                                    if(callMethod(phone,"getServiceStateTracker")!=tr)return;
                                    int old=num(ctrl,"getOverrideNetworkType");
                                    callMethod(ctrl,"updateOverrideNetworkType");
                                    int now=num(ctrl,"getOverrideNetworkType");
                                    note(key(num(phone,"getPhoneId"),"refresh"),old+"->"+now);
                                } catch(Throwable t){warn("iconRefresh",t);}
                            }
                        });
                        break;
                    }
                    case DISPLAY: {
                        Object phone=getObjectField(h.thisObject,"mPhone");
                        if(phone==null)return;
                        int id=num(phone,"getPhoneId");
                        if(!slot(id))return;
                        Object tr=callMethod(phone,"getServiceStateTracker"), ss=getObjectField(h.thisObject,"mServiceState");
                        if(tr==null || ss==null || !attached)return;
                        if(advanced(tr,ss,id))h.setResult(5);
                        break;
                    }
                    case REFRESH: {
                        Object phone=h.args[0]; if(phone==null)return;
                        Object ss=callMethod(phone,"getServiceState");
                        if(phone==null || ss==null || !ready(ps(ss)))return;
                        Object tr=callMethod(phone,"getServiceStateTracker");
                        if(tr==null)return;
                        StockRead.start(tr,phone);
                        List<?> raw=(List<?>)getObjectField(tr,"mLastPhysicalChannelConfigList");
                        if(raw==null || raw.isEmpty())return;
                        List<?> enriched=channels(tr,ss,raw);
                        if(enriched!=raw) callMethod(h.thisObject,"notifyPhysicalChannelConfig",phone,enriched);
                        break;
                    }
                }
            } catch(Throwable t) {warn("after"+what,t);}
        }
    }
    private static boolean advanced(Object tr,Object ss,int id) {
        Object n=ps(ss);
        if(!ready(n))return false;
        int tech=num(n,"getAccessNetworkTechnology"),nr=num(ss,"getNrState");
        Object token=getObjectField(tr,"mNrIconType");
        int icon=token==null?-1:num(token,"get");
        boolean ca=yes(n,"isUsingCarrierAggregation");
        boolean active=Rules.advanced(true,tech,nr,icon);
        note(key(id,"decision"),"tech="+tech+" nr="+nr+" qti="+icon+" ca="+ca+" advanced="+active);
        return active;
    }
    // Build a copy for published channel data, never alter the modem packet or SST state.
    private static List<?> channels(Object tr,Object ss,List<?> list) {
        if(ss==null || list.isEmpty() || builder==null)return list;
        int id=num(tr,"getPhoneId");
        if(!slot(id))return list;
        Object n=ps(ss);
        if(!ready(n) || num(n,"getAccessNetworkTechnology")!=20)return list;
        Object cell=callMethod(n,"getCellIdentity");
        if(cell==null || !cell.getClass().getName().equals("android.telephony.CellIdentityNr"))return list;
        int[] bands=(int[])callMethod(cell,"getBands");
        if(bands==null || bands.length!=1)return list;
        int arfcn=num(cell,"getNrarfcn"),pci=num(cell,"getPci");
        boolean confirmed=yes(n,"isUsingCarrierAggregation") && num(ss,"getNrState")==3;
        int count=0,primary=-1;
        for(int i=0;i<list.size();i++) {
            Object p=list.get(i);
            if(p==null)return list;
            int rat=num(p,"getNetworkType");
            if(rat!=20 && !(rat==0 && confirmed))return list;
            int status=num(p,"getConnectionStatus");
            if(status==1) {if(primary!=-1)return list;primary=i;}
            if(status==2)count++;
        }
        if(primary<0)return list;
        // Only infer unnamed carriers when the same NR registration confirms CA
        // and there is one primary plus same-bearer secondary information.
        if(num(list.get(primary),"getNetworkType")==0 && count==0)return list;
        Object p=list.get(primary);
        int b=num(p,"getBand"),dl=num(p,"getDownlinkChannelNumber"),pc=num(p,"getPhysicalCellId");
        if(!Rules.validPrimary(b,dl,pc,bands[0],arfcn,pci))return list;
        if(b==bands[0] && dl==arfcn && pc==pci && num(p,"getNetworkType")==20) {
            boolean missing=false;
            for(Object item:list)if(num(item,"getNetworkType")==0)missing=true;
            if(!missing)return list;
        }
        Object copy=newInstance(builder,p);
        if(num(p,"getNetworkType")==0)callMethod(copy,"setNetworkType",20);
        callMethod(copy,"setBand",bands[0]);
        callMethod(copy,"setDownlinkChannelNumber",arfcn);
        if(pc!=pci && (pc!=0 || (b==0 && dl==0)))callMethod(copy,"setPhysicalCellId",pci);
        ArrayList<Object> out=new ArrayList<Object>(list);
        out.set(primary,callMethod(copy,"build"));
        if(confirmed && count>0) {
            int[] contexts=(int[])callMethod(p,"getContextIds");
            for(int i=0;i<list.size();i++) {
                Object sec=list.get(i);
                if(num(sec,"getConnectionStatus")!=2 || num(sec,"getNetworkType")!=0)continue;
                if(contexts==null || contexts.length==0 || !Arrays.equals(contexts,(int[])callMethod(sec,"getContextIds")))continue;
                Object sc=newInstance(builder,sec);
                callMethod(sc,"setNetworkType",20);
                out.set(i,callMethod(sc,"build"));
            }
        }
        note(key(id,"primary"),"band="+bands[0]+" secondaryReports="+count);
        return out;
    }
    private static void install(Class<?> c,String name,Object... params) {
        try {findAndHookMethod(c,name,params);}catch(Throwable t){warn(name,t);}
    }
    private static synchronized void attach(Class<?> type) {
        if(attached)return;
        findAndHookMethod(type,"updateNrCaState","android.telephony.ServiceState",new Hook(FLY));
        install(type,"updateNrStateAndNotify",new Hook(ICON_CHANGED));
        attached=true;
        note("tracker","attached");
    }
    @Override public void handleLoadPackage(LoadPackageParam p) {
        if(!"com.android.phone".equals(p.packageName) || !"com.android.phone".equals(p.processName))return;
        try {
            ClassLoader cl=p.classLoader;
            if(!"manet".equals(getStaticObjectField(findClass("android.os.Build",cl),"DEVICE")))return;
            if(!Integer.valueOf(36).equals(getStaticObjectField(findClass("android.os.Build$VERSION",cl),"SDK_INT")))return;
            findClass("android.telephony.ServiceState",cl).getDeclaredMethod("setNrCaState",boolean.class);
            note("loaded","2.3 dual");
            Class<?> state=findClass("android.telephony.ServiceState",cl);
            install(state,"rilRadioTechnologyToNetworkType",int.class,new Hook(RAT));
            install(findClass(TEL+"CellularNetworkService$CellularNetworkServiceProvider",cl),
                "getNetworkRegistrationInfoAidl",int.class,int.class,"android.hardware.radio.network.RegStateResult",new Hook(REG));
            XposedBridge.hookAllConstructors(findClass(TEL+"ServiceStateTracker",cl),new Hook(CREATE));
            install(findClass(TEL+"NetworkTypeController",cl),"getCurrentOverrideNetworkType",new Hook(DISPLAY));
            Class<?> channel=findClass("android.hardware.radio.network.PhysicalChannelConfig",cl);
            install(findClass(TEL+"NetworkIndication",cl),"currentPhysicalChannelConfigs",int.class,Array.newInstance(channel,0).getClass(),new Hook(CHANNEL));
            builder=findClass("android.telephony.PhysicalChannelConfig$Builder",cl);
            Class<?> notify=findClass(TEL+"DefaultPhoneNotifier",cl), phone=findClass(TEL+"Phone",cl);
            install(notify,"notifyPhysicalChannelConfig",phone,List.class,new Hook(NOTIFY));
            install(notify,"notifyServiceState",phone,new Hook(REFRESH));
        } catch(Throwable t) {warn("load",t);}
    }
}

