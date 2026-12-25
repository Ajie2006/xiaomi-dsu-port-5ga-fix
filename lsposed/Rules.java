package dev.manet.unicomnr;

/** No global registration cache. All inputs belong to one Phone and one snapshot. */
final class Rules {
    static boolean token(int rat) {return rat==30;}
    static boolean advanced(boolean registered,int tech,int nrState,int icon) {
        if (!registered || nrState!=3 || (tech!=20 && tech!=13)) return false;
        // Xiaomi HyperNetworkTypeManagerImplExt uses QTI 2. A valid basic icon wins over CA.
        return icon==2;
    }
    static boolean validPrimary(int band,int dl,int pci,int cellBand,int cellDl,int cellPci) {
        return cellBand>0 && cellBand<1025 && cellDl>0 && cellDl<=3279165 &&
            cellPci>=0 && cellPci<=1007 && (band==0 || band==cellBand) &&
            (dl==0 || dl==Integer.MAX_VALUE || dl==cellDl) &&
            (pci==0 || pci==-1 || pci==Integer.MAX_VALUE || pci==cellPci);
    }
    private Rules() {}
}
