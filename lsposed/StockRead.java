package dev.manet.unicomnr;

import java.io.*;
import java.lang.reflect.*;
import java.nio.*;
import java.util.concurrent.*;
import static de.robv.android.xposed.XposedHelpers.*;

/** Diagnostic only. Load the owner's verified manet library in a separate loader.
 * Never issue a setter, never block telephony's handlers on a modem response. */
final class StockRead {
    private static volatile boolean started;
    private static void log(String label,String val) {Bridge.note("stock/"+label,val);}
    private static String problem(Throwable t) {
        while(t.getCause()!=null && t.getCause()!=t)t=t.getCause();
        String s=t.getClass().getSimpleName();
        return s.substring(0,Math.min(125,s.length()));
    }
    private static ByteBuffer source(String file) throws IOException {
        try(InputStream input=StockRead.class.getClassLoader().getResourceAsStream("assets/"+file+".bin")){
            if(input==null)throw new IOException(file);
            ByteArrayOutputStream os=new ByteArrayOutputStream();
            byte[] temp=new byte[16384];int r;while((r=input.read(temp))!=-1)os.write(temp,0,r);
            return ByteBuffer.wrap(os.toByteArray());
        }
    }
    static synchronized void start(final Object tr,final Object phone) {
        if(started)return;
        started=true;
        Thread t=new Thread(new Runnable(){ public void run() {
            try {
                Thread.sleep(12500);
                ClassLoader parent=Class.forName("android.os.Build").getClassLoader();
                ByteBuffer[] libs={source("manet"),source("qcrilhook"),source("qti-telephony-utils")};
                ClassLoader cl=(ClassLoader)Class.forName("dalvik.system.InMemoryDexClassLoader")
                    .getConstructor(ByteBuffer[].class,ClassLoader.class).newInstance(libs,parent);
                Class<?> api=cl.loadClass("com.xiaomi.mirilhook.MiRilHook");
                Class<?> cb=cl.loadClass("com.xiaomi.mirilhook.MiRilHookCallback");
                final CountDownLatch ready=new CountDownLatch(1);
                Object listener=Proxy.newProxyInstance(cl,new Class<?>[]{cb},new InvocationHandler(){
                    public Object invoke(Object self, Method method,Object[] args) {
                        String name=method.getName();
                        if(name.equals("onQcRilHookReady"))ready.countDown();
                        if(name.equals("equals"))return self==args[0];
                        if(name.equals("hashCode"))return System.identityHashCode(self);
                        if(name.equals("toString"))return "ManetRead";
                        return null;
                    }
                });
                // Construct with a Looper on this worker, Binder callbacks use the app main thread.
                Class.forName("android.os.Looper").getMethod("prepare").invoke(null);
                Object hook=api.getConstructor(Class.forName("android.content.Context"),cb).newInstance(callMethod(phone,"getContext"),listener);
                if(!ready.await(10,TimeUnit.SECONDS)){log("init","no ready callback");return;}
                log("init","ready");
                for(int i=0;i<2;i++) {
                    Object f=callMethod(hook,"getNr5gFreq",i);
                    Object pci=callMethod(hook,"getNr5gPci",i);
                    Object bw=callMethod(hook,"getNr5gBandWidth",i);
                    if(Integer.valueOf(65535).equals(bw)||Integer.valueOf(65535).equals(f)||Integer.valueOf(65535).equals(pci))
                        log("SIM"+(i+1),"bandwidth=unavailable");
                    else log("SIM"+(i+1),"bandwidthRaw="+bw);
                    for(int feature:new int[]{7,20,29}) {
                        byte[] b=(byte[])callMethod(hook,"qcRilFeatureQueryCmn",feature,11,i);
                        String status="no response";
                        if(b!=null&&b.length>0&&b.length<=4) {
                            int v=0;for(int j=b.length-1;j>=0;j--)v=v*256+(b[j]&255);
                            status="raw="+v+" length="+b.length;
                        }
                        log("SIM"+(i+1)+"/feature"+feature,status);
                    }
                }
            }catch(Throwable t){log("failure",problem(t));}
        }},"Manet-StockRead");
        t.setDaemon(true);t.start();
    }
}
