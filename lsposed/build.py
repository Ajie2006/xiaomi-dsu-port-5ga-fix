from pathlib import Path as P
import subprocess,os,zipfile,secrets
os.chdir(P(__file__).resolve().parent)
bt=P.home()/'dsh/_fp_capture/tools/android-14'
jdk=P('C:/Program Files/Java/jdk-21.0.12.1/bin')
api={
'IXposedHookLoadPackage':'interface IXposedHookLoadPackage {void handleLoadPackage(de.robv.android.xposed.callbacks.XC_LoadPackage.LoadPackageParam p) throws Throwable;}',
'callbacks/XC_LoadPackage':'class XC_LoadPackage {public static class LoadPackageParam {public String packageName,processName; public ClassLoader classLoader;}}',
'XC_MethodHook':'class XC_MethodHook {public class Unhook {} public static class MethodHookParam { public Object thisObject; public Object[] args;public native boolean hasThrowable();public native Object getResult();public native void setResult(Object v);} protected void beforeHookedMethod(MethodHookParam h) throws Throwable {} protected void afterHookedMethod(MethodHookParam h) throws Throwable {}}',
'XposedBridge':'class XposedBridge {public static native void log(String s);public static native java.util.Set<XC_MethodHook.Unhook> hookAllConstructors(Class<?> c,XC_MethodHook h);}',
'XposedHelpers':'''class XposedHelpers {
public static native Object newInstance(Class<?> t,Object... a);public static native Class<?> findClass(String s,ClassLoader cl);
public static native XC_MethodHook.Unhook findAndHookMethod(Class<?> c,String s,Object... a);
public static native Object getObjectField(Object o,String f);
public static native Object getStaticObjectField(Class<?> c,String f);
public static native int getIntField(Object o,String f);
public static native Object callMethod(Object o,String m,Object... a);
}'''}
def run(*cmd):subprocess.run([str(i) for i in cmd],check=True)
src=[]
for name,code in api.items():
 f=P('build/stubs/'+name+'.java')
 f.parent.mkdir(exist_ok=True,parents=True)
 f.write_text('package de.robv.android.xposed'+('.callbacks' if '/' in name else '')+'; public '+code)
 src.append(f)
run(jdk/'javac.exe','--release','8','-g:none','-parameters','-Xlint:-options','-d','build/api',*src)
run(jdk/'javac.exe','--release','8','-g:none','-parameters','-Xlint:-options','-cp','build/api','-d','build/dualclasses','Bridge.java','Rules.java','StockRead.java')
run(jdk/'java.exe','-cp',bt/'lib/d8.jar','com.android.tools.r8.D8','--min-api','34','--classpath','build/api','--output','build',*P('build/dualclasses').rglob('*.class'))
import hashlib
stock=P('D:/DNA/DNA_70/decomp/system_ext/framework/xiaomi-telephony-common.jar')
assert hashlib.sha256(stock.read_bytes()).hexdigest().upper()=='19A1E0D6107B4A123F752CE9F82B2D56FBE9783F7ADD8F183D6F4C59573FA797'
with zipfile.ZipFile(stock) as z:P('assets/manet.bin').write_bytes(z.read('classes.dex'))
for stem,digest in [('qcrilhook','3796a637823e1f650ca782ec03b63eb49a7003e87d49bf0847de60c199b62c01'),('qti-telephony-utils','73f2fde1213dc40bbfc9f22251473028c64dfe93291dfe237265c235998e53a3')]:
 f=stock.with_name(stem+'.jar')
 if hashlib.sha256(f.read_bytes()).hexdigest()!=digest:raise ValueError(stem)
 with zipfile.ZipFile(f) as z:P('assets/'+stem+'.bin').write_bytes(z.read('classes.dex'))
run(bt/'aapt2.exe','compile'  ,'--dir','res','-o','build/resources.zip')
run(bt/'aapt2.exe','link','-I','../shutdown_dialog_fix/framework-res.apk','--manifest','AndroidManifest.xml','-A','assets','-o','build/base.apk','build/resources.zip')
with zipfile.ZipFile('build/base.apk','a') as z:z.write('build/classes.dex','classes.dex')
run(bt/'zipalign.exe','-f','4','build/base.apk','build/aligned.apk')
key=P('build/test.p12')
pw=P('build/test.pass')
if not key.exists():
 pw.write_text(secrets.token_urlsafe(24))
 run(jdk/'keytool.exe','-genkeypair','-keystore',key,'-storepass:file',pw,'-alias','nr','-keyalg','RSA','-keysize','3072','-validity','5000','-dname','CN=Manet NR local test')
sign=[jdk/'java.exe','-jar',bt/'lib/apksigner.jar']
out='Manet-Dual-NR.apk'
run(*sign,'sign','--ks',key,'--ks-pass','file:'+str(pw),'--out',out,'build/aligned.apk')
run(*sign,'verify','--verbose',out)
run(bt/'zipalign.exe','-c','4',out)
with zipfile.ZipFile(out) as z:
 assert z.read('assets/xposed_init').strip()==b'dev.manet.unicomnr.Bridge'
 assert z.testzip()==None


