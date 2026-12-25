package com.meizu.internal.telephony;

import android.content.Context;
import android.os.Handler;
import android.provider.Settings;
import android.telephony.CellIdentity;
import android.telephony.CellIdentityNr;
import android.telephony.NetworkRegistrationInfo;
import android.telephony.PhysicalChannelConfig;
import android.telephony.Rlog;
import android.telephony.ServiceState;
import android.telephony.TelephonyDisplayInfo;
import com.android.internal.telephony.DisplayInfoController;
import com.android.internal.telephony.GsmCdmaPhone;
import com.android.internal.telephony.Phone;
import com.android.internal.telephony.ServiceStateTracker;
import com.qti.extphone.NrIconType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * Native ROM implementation of K70 Pro (manet) dual-SIM 5G-A (2.3 rules) for Flyme Android 16.
 * No Xposed/LSPosed hooks, no modem writes, no fabricated secondary carrier parameters.
 */
public final class ManetNrNative {
    private static final String TAG = "ManetNR";

    private static volatile Field fNtc;
    private static volatile Field fDisplayInfo;
    private static volatile Field fDisplayRegs;
    private static volatile Field fLastPcc;
    private static volatile Field fNrIcon;
    private static volatile Method mUpdateOverride;
    private static volatile Method mGetHandler;
    private static volatile Method mNotifyRegs;

    private ManetNrNative() {}

    private static boolean slot(int id) {
        return id == 0 || id == 1;
    }

    private static NetworkRegistrationInfo ps(ServiceState ss) {
        return ss == null ? null : ss.getNetworkRegistrationInfo(2, 1);
    }

    private static boolean ready(NetworkRegistrationInfo n) {
        return n != null && n.getDomain() == 2 && n.getTransportType() == 1 && n.isRegistered();
    }

    public static boolean validPrimary(int band, int dl, int pci, int cellBand, int cellDl, int cellPci) {
        return cellBand > 0 && cellBand < 1025 && cellDl > 0 && cellDl <= 3279165
                && cellPci >= 0 && cellPci <= 1007
                && (band == 0 || band == cellBand)
                && (dl == 0 || dl == Integer.MAX_VALUE || dl == cellDl)
                && (pci == 0 || pci == -1 || pci == Integer.MAX_VALUE || pci == cellPci);
    }

    public static boolean advancedRule(boolean registered, int tech, int nrState, int icon) {
        if (!registered || nrState != 3 || (tech != 20 && tech != 13)) return false;
        return icon == 2;
    }

    private static int readIcon(Object tr) {
        if (tr == null) return -1;
        try {
            Field f = fNrIcon;
            if (f == null) {
                Class<?> c = tr.getClass();
                while (c != null) {
                    try {
                        f = c.getDeclaredField("mNrIconType");
                        f.setAccessible(true);
                        fNrIcon = f;
                        break;
                    } catch (NoSuchFieldException ignored) {
                        c = c.getSuperclass();
                    }
                }
            }
            if (f == null) return -1;
            Object tok = f.get(tr);
            if (tok instanceof NrIconType) return ((NrIconType) tok).get();
            return -1;
        } catch (Throwable t) {
            return -1;
        }
    }

    private static boolean isNrCaEnabledByUser(Context ctx) {
        if (ctx == null) return true;
        try {
            return Settings.Global.getInt(ctx.getContentResolver(), "mz_nr_ca_enable", 1) != 0;
        } catch (Throwable ignored) {
            return true;
        }
    }

    private static boolean isAdvanced(Context ctx, ServiceState ss, int icon) {
        if (!isNrCaEnabledByUser(ctx)) return false;
        NetworkRegistrationInfo n = ps(ss);
        if (!ready(n)) return false;
        return advancedRule(true, n.getAccessNetworkTechnology(), ss.getNrState(), icon);
    }

    /** Called at end of MzServiceStateTracker.updateNrCaState(ServiceState) and before notify in updateNrStateAndNotify(). */
    public static boolean applyNrCaState(int phoneId, Phone phone, ServiceState ss, NrIconType nrIconType) {
        try {
            if (ss == null || !slot(phoneId)) return false;
            Context ctx = phone == null ? null : phone.getContext();
            int icon = nrIconType == null ? -1 : nrIconType.get();
            boolean active = isAdvanced(ctx, ss, icon);
            ss.setNrCaState(active);
            return active;
        } catch (Throwable t) {
            Rlog.w(TAG, "applyNrCaState failed: " + t.getClass().getSimpleName());
            return false;
        }
    }

    /** Called at end of MzGsmCdmaPhone.mzSetNrCaEnable() when user toggles Developer Options CA switch. */
    public static void onNrCaToggleChanged(Phone phone) {
        try {
            if (phone == null || !slot(phone.getPhoneId())) return;
            ServiceStateTracker tr = phone.getServiceStateTracker();
            ServiceState ss = phone.getServiceState();
            if (tr == null || ss == null) return;
            boolean active = isAdvanced(phone.getContext(), ss, readIcon(tr));
            ss.setNrCaState(active);
            if (phone instanceof GsmCdmaPhone) {
                ((GsmCdmaPhone) phone).notifyServiceStateChanged(ss);
            }
            onNrIconChanged(tr, phone);
        } catch (Throwable t) {
            Rlog.w(TAG, "onNrCaToggleChanged failed: " + t.getClass().getSimpleName());
        }
    }

    private static Object getField(Object obj, Field cached, String name) throws Exception {
        if (cached == null) {
            Class<?> c = obj.getClass();
            while (c != null) {
                try {
                    cached = c.getDeclaredField(name);
                    cached.setAccessible(true);
                    break;
                } catch (NoSuchFieldException ignored) {
                    c = c.getSuperclass();
                }
            }
        }
        return cached == null ? null : cached.get(obj);
    }

    private static Field findField(Class<?> c, String name) {
        while (c != null) {
            try {
                Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                return f;
            } catch (NoSuchFieldException ignored) {
                c = c.getSuperclass();
            }
        }
        return null;
    }

    private static Method findMethod(Class<?> c, String name) {
        while (c != null) {
            try {
                Method m = c.getDeclaredMethod(name);
                m.setAccessible(true);
                return m;
            } catch (NoSuchMethodException ignored) {
                c = c.getSuperclass();
            }
        }
        return null;
    }

    private static TelephonyDisplayInfo withAdvanced(TelephonyDisplayInfo info) {
        return new TelephonyDisplayInfo(
                info.getNetworkType(),
                5, // OVERRIDE_NETWORK_TYPE_NR_ADVANCED
                info.isRoaming(),
                info.isNtn(),
                info.isSatelliteConstrainedData());
    }

    private static void setDicDisplayInfo(DisplayInfoController dic, TelephonyDisplayInfo info) {
        try {
            Field f = fDisplayInfo;
            if (f == null) {
                f = findField(dic.getClass(), "mTelephonyDisplayInfo");
                fDisplayInfo = f;
            }
            if (f != null) f.set(dic, info);
        } catch (Throwable ignored) {}
    }

    /** Called in MzGsmCdmaPhone.notifyDisplayInfoChanged(TelephonyDisplayInfo) before super. */
    public static TelephonyDisplayInfo fixDisplayInfo(Phone phone, TelephonyDisplayInfo info) {
        try {
            if (phone == null || info == null || !slot(phone.getPhoneId())) return info;
            ServiceStateTracker tr = phone.getServiceStateTracker();
            ServiceState ss = phone.getServiceState();
            if (tr == null || ss == null) return info;
            if (isAdvanced(phone.getContext(), ss, readIcon(tr)) && info.getOverrideNetworkType() != 5) {
                TelephonyDisplayInfo fixed = withAdvanced(info);
                DisplayInfoController dic = phone.getDisplayInfoController();
                if (dic != null) setDicDisplayInfo(dic, fixed);
                return fixed;
            }
        } catch (Throwable t) {
            Rlog.w(TAG, "fixDisplayInfo failed: " + t.getClass().getSimpleName());
        }
        return info;
    }

    /** Called at end of MzServiceStateTracker.updateNrStateAndNotify(). */
    public static void onNrIconChanged(final ServiceStateTracker tr, final Phone phone) {
        try {
            if (tr == null || phone == null || !slot(phone.getPhoneId())) return;
            final DisplayInfoController dic = phone.getDisplayInfoController();
            if (dic == null) return;
            Field fn = fNtc;
            if (fn == null) {
                fn = findField(dic.getClass(), "mNetworkTypeController");
                fNtc = fn;
            }
            if (fn == null) return;
            final Object ctrl = fn.get(dic);
            if (ctrl == null) return;
            Method mh = mGetHandler;
            if (mh == null) {
                mh = findMethod(ctrl.getClass(), "getHandler");
                mGetHandler = mh;
            }
            if (mh == null) return;
            Handler handler = (Handler) mh.invoke(ctrl);
            if (handler == null) return;
            handler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        if (phone.getServiceStateTracker() != tr) return;
                        Method mu = mUpdateOverride;
                        if (mu == null) {
                            mu = findMethod(ctrl.getClass(), "updateOverrideNetworkType");
                            mUpdateOverride = mu;
                        }
                        if (mu != null) mu.invoke(ctrl);
                        // If qti transitioned 1->2 while Android override stayed NONE, push NR_ADVANCED now.
                        ServiceState ss = phone.getServiceState();
                        TelephonyDisplayInfo cur = dic.getTelephonyDisplayInfo();
                        if (ss != null && cur != null && isAdvanced(phone.getContext(), ss, readIcon(tr)) && cur.getOverrideNetworkType() != 5) {
                            TelephonyDisplayInfo fixed = withAdvanced(cur);
                            setDicDisplayInfo(dic, fixed);
                            Field fr = fDisplayRegs;
                            if (fr == null) {
                                fr = findField(dic.getClass(), "mTelephonyDisplayInfoChangedRegistrants");
                                fDisplayRegs = fr;
                            }
                            if (fr != null) {
                                Object regs = fr.get(dic);
                                if (regs != null) {
                                    Method mr = mNotifyRegs;
                                    if (mr == null) {
                                        mr = findMethod(regs.getClass(), "notifyRegistrants");
                                        mNotifyRegs = mr;
                                    }
                                    if (mr != null) mr.invoke(regs);
                                }
                            }
                            phone.notifyDisplayInfoChanged(fixed);
                        }
                    } catch (Throwable t) {
                        Rlog.w(TAG, "onNrIconChanged run failed: " + t.getClass().getSimpleName());
                    }
                }
            });
        } catch (Throwable t) {
            Rlog.w(TAG, "onNrIconChanged failed: " + t.getClass().getSimpleName());
        }
    }

    /** Called in MzGsmCdmaPhone.notifyPhysicalChannelConfig(List) before super. */
    public static List<PhysicalChannelConfig> enrichChannels(Phone phone, List<PhysicalChannelConfig> list) {
        try {
            if (phone == null || list == null || list.isEmpty() || !slot(phone.getPhoneId())) return list;
            ServiceState ss = phone.getServiceState();
            if (ss == null) return list;
            NetworkRegistrationInfo n = ps(ss);
            if (!ready(n) || n.getAccessNetworkTechnology() != 20) return list;
            CellIdentity cell = n.getCellIdentity();
            if (!(cell instanceof CellIdentityNr)) return list;
            CellIdentityNr nrCell = (CellIdentityNr) cell;
            int[] bands = nrCell.getBands();
            if (bands == null || bands.length != 1) return list;
            int arfcn = nrCell.getNrarfcn();
            int pci = nrCell.getPci();
            boolean confirmed = n.isUsingCarrierAggregation() && ss.getNrState() == 3;
            int count = 0;
            int primary = -1;
            for (int i = 0; i < list.size(); i++) {
                PhysicalChannelConfig p = list.get(i);
                if (p == null) return list;
                int rat = p.getNetworkType();
                if (rat != 20 && !(rat == 0 && confirmed)) return list;
                int status = p.getConnectionStatus();
                if (status == 1) {
                    if (primary != -1) return list;
                    primary = i;
                }
                if (status == 2) count++;
            }
            if (primary < 0) return list;
            PhysicalChannelConfig p = list.get(primary);
            if (p.getNetworkType() == 0 && count == 0) return list;
            int b = p.getBand();
            int dl = p.getDownlinkChannelNumber();
            int pc = p.getPhysicalCellId();
            if (!validPrimary(b, dl, pc, bands[0], arfcn, pci)) return list;
            if (b == bands[0] && dl == arfcn && pc == pci && p.getNetworkType() == 20) {
                boolean missing = false;
                for (PhysicalChannelConfig item : list) {
                    if (item.getNetworkType() == 0) {
                        missing = true;
                        break;
                    }
                }
                if (!missing) return list;
            }
            PhysicalChannelConfig.Builder copy = new PhysicalChannelConfig.Builder(p);
            if (p.getNetworkType() == 0) copy.setNetworkType(20);
            copy.setBand(bands[0]);
            copy.setDownlinkChannelNumber(arfcn);
            if (pc != pci && (pc != 0 || (b == 0 && dl == 0))) copy.setPhysicalCellId(pci);
            ArrayList<PhysicalChannelConfig> out = new ArrayList<PhysicalChannelConfig>(list);
            out.set(primary, copy.build());
            if (confirmed && count > 0) {
                int[] contexts = p.getContextIds();
                for (int i = 0; i < list.size(); i++) {
                    PhysicalChannelConfig sec = list.get(i);
                    if (sec.getConnectionStatus() != 2 || sec.getNetworkType() != 0) continue;
                    if (contexts == null || contexts.length == 0 || !Arrays.equals(contexts, sec.getContextIds())) continue;
                    PhysicalChannelConfig.Builder sc = new PhysicalChannelConfig.Builder(sec);
                    sc.setNetworkType(20);
                    out.set(i, sc.build());
                }
            }
            return out;
        } catch (Throwable t) {
            Rlog.w(TAG, "enrichChannels failed: " + t.getClass().getSimpleName());
            return list;
        }
    }

    /** Called in MzGsmCdmaPhone.notifyServiceStateChanged(ServiceState) after super.notifyServiceStateChangedP(ss). */
    @SuppressWarnings("unchecked")
    public static void refreshChannels(Phone phone, ServiceState ss) {
        try {
            if (phone == null || ss == null || !ready(ps(ss)) || !slot(phone.getPhoneId())) return;
            ServiceStateTracker tr = phone.getServiceStateTracker();
            if (tr == null) return;
            Field fl = fLastPcc;
            if (fl == null) {
                fl = findField(tr.getClass(), "mLastPhysicalChannelConfigList");
                fLastPcc = fl;
            }
            if (fl == null) return;
            List<PhysicalChannelConfig> raw = (List<PhysicalChannelConfig>) fl.get(tr);
            if (raw == null || raw.isEmpty()) return;
            List<PhysicalChannelConfig> enriched = enrichChannels(phone, raw);
            if (enriched != raw) {
                phone.notifyPhysicalChannelConfig(enriched);
            }
        } catch (Throwable t) {
            Rlog.w(TAG, "refreshChannels failed: " + t.getClass().getSimpleName());
        }
    }
}
