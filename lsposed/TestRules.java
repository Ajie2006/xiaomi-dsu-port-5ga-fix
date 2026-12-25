package dev.manet.unicomnr;
public class TestRules {
    static int checks;
    static void check(boolean result){if(!result)throw new AssertionError("case "+checks);checks++;}
    public static void main(String[] args) {
        for(int rat=0;rat<=121;rat++)check(Rules.token(rat)==(rat==30));
        for(int slot=0;slot<2;slot++) {
            for (int icon:new int[]{-1,0,1,2,3})  {
                check(Rules.advanced(true,20,3,icon)==(icon==2));
                check(!Rules.advanced(false,20,3,icon));
                check(!Rules.advanced(true,20,0,icon));
                check(!Rules.advanced(true,0,3,icon));
                check(!Rules.advanced(true,13,0,icon));
            }
        }
        check(Rules.validPrimary(0,0,0,78,633984,15));
        check(!Rules.validPrimary(41,0,0,78,633984,15));
        check(!Rules.validPrimary(0,121345,0,78,633984,15));
        check(!Rules.validPrimary(0,0,16,78,633984,15));
        check(!Rules.validPrimary(0,0,0,0,633984,15));
        check(!Rules.validPrimary(0,0,0,78,Integer.MAX_VALUE,15));
        check(!Rules.validPrimary(0,0,0,78,633984,Integer.MAX_VALUE));
        System.out.println(checks+" checks passed");
    }
}
