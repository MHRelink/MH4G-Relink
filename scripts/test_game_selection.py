"""Exercise the actual selection methods without Android or player data."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_jpn_files import block

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/com/mh4u/port"


def main():
    selection = (JAVA / "GameSelectionActivity.java").read_text(encoding="utf-8")
    application = (JAVA / "ProfileApplication.java").read_text(encoding="utf-8")
    provider = (JAVA / "LogProvider.java").read_text(encoding="utf-8")
    methods = (block(selection, "private void chooseRequested(")
               + block(selection, "private boolean shouldShowSelector(")
               + block(selection, "private void choose(") + block(selection, "private void openGame("))
    has_selection = block(application, "static boolean hasSelection(")
    has_selection = has_selection.replace("Context c", "Object c")
    known = block(provider, "private static boolean known(")
    harness = r'''
import java.io.*; import java.util.*;
public class SelectionCheck {
 static int writes, starts; static boolean writeFails; static String savedSelection="";
 static String target; static List<Integer> killed = new ArrayList<>();
 static class GameProfile { static String PROFILE = "mh4u"; static String[] PROFILES={"mh4u","mh4g"}; }
 static class Context {} static class GameActivity { static boolean entered; }
 static class GameFolderActivity {} static class BuilderActivity {}
 static class LauncherLocale { static String text(String en,String es){return en;} }
 static class BuilderService { static boolean active; static boolean busy() {return active;} }
 static class TextView { String text; void setText(String s) {text=s;} }
 static class Process { static int myUid(){return 10;} static int myPid(){return 7;} static void killProcess(int p){killed.add(p);} }
 static class PhoenixActivity { static String EXTRA_PID="pid"; }
 static class Intent {
  static int FLAG_ACTIVITY_NEW_TASK=1;
  String requested;boolean show;Intent(String p){requested=p;}String getStringExtra(String k){return requested;}boolean getBooleanExtra(String k,boolean d){return show;}
  Intent(Object c, Class<?> t){target=t.getSimpleName();} void addFlags(int f){} void putExtra(String k,int v){}
 }
 static class ProfileApplication { static File selection(Object c){return new File("selected_game.txt");} HAS_SELECTION }
 static class AppHome { static String read(File f){return savedSelection;} static void write(File f,String s)throws IOException{if(writeFails)throw new IOException("full");writes++;savedSelection=s;} }
 static class ActivityManager {
  static class RunningAppProcessInfo { int uid,pid;String processName; RunningAppProcessInfo(int u,int p,String n){uid=u;pid=p;processName=n;} }
  List<RunningAppProcessInfo> getRunningAppProcesses(){return Arrays.asList(
   new RunningAppProcessInfo(10,8,"test:share"),new RunningAppProcessInfo(11,9,"test:share"),
   new RunningAppProcessInfo(10,10,"test:phoenix"));}
 }
 static class Uri { String authority,path;Uri(String a,String p){authority=a;path=p;}String getAuthority(){return authority;}String getPath(){return path;} }
 static String AUTHORITY="test.logs", NAME="mh4g-log.txt", ZIP="mh4g-log.zip";
 static String ACTIVITY_SERVICE="activity", EXTRA_PROFILE="test.PROFILE", EXTRA_SHOW_SELECTOR="test.SHOW_SELECTOR";
 Object getSystemService(String s){return new ActivityManager();} String getPackageName(){return "test";}
 void startActivity(Intent i){starts++;} void finish(){}
 METHODS
 KNOWN
 static int checks; static void check(boolean b){if(!b)throw new AssertionError("check "+(++checks));checks++;}
 public static void main(String[] args){
  SelectionCheck s=new SelectionCheck();TextView v=new TextView();
  check(s.shouldShowSelector(new Intent(null)));savedSelection="mh4g";check(!s.shouldShowSelector(new Intent(null)));
  savedSelection="unsupported";check(s.shouldShowSelector(new Intent(null)));
  check(s.shouldShowSelector(new Intent("mh4g")));Intent force=new Intent(null);force.show=true;check(s.shouldShowSelector(force));
  savedSelection="";
  for(String p:new String[]{null,"","other","../mh4g","MH4G"}) s.chooseRequested(new Intent(p),v);
  check(writes==0 && starts==0 && killed.isEmpty());
  s.choose("mh4u",v);check(writes==1 && starts==1 && target.equals("PhoenixActivity") && savedSelection.equals("mh4u") && killed.equals(Arrays.asList(8,7)));writes=0;starts=0;killed.clear();
  s.choose("mh4u",v);check(writes==0 && starts==1 && target.equals("GameFolderActivity"));starts=0;
  BuilderService.active=true;s.chooseRequested(new Intent("mh4g"),v);check(writes==0 && starts==0 && killed.isEmpty());
  BuilderService.active=false;s.chooseRequested(new Intent("mh4g"),v);
  check(writes==1 && starts==1 && target.equals("PhoenixActivity") && killed.equals(Arrays.asList(8,7)));
  writes=0;starts=0;killed.clear();
  GameActivity.entered=true;s.choose("mh4g",v);check(writes==0 && starts==0 && killed.isEmpty());
  GameActivity.entered=false;BuilderService.active=true;s.choose("mh4g",v);check(writes==0 && killed.isEmpty());
  savedSelection="mh4u";s.choose("mh4u",v);check(writes==0 && target.equals("BuilderActivity"));
  BuilderService.active=false;writeFails=true;s.choose("mh4g",v);check(writes==0 && killed.isEmpty() && v.text.contains("full"));
  writeFails=false;s.choose("mh4g",v);check(writes==1 && target.equals("PhoenixActivity") && killed.equals(Arrays.asList(8,7)));
  check(known(new Uri("test.logs","/mh4g-log.txt")));check(known(new Uri("test.logs","/mh4g-log.zip")));
  check(!known(new Uri("test.logs","/mh4u-log.txt")));check(!known(new Uri("other","/mh4g-log.txt")));
  check(!known(new Uri("test.logs","/other/mh4g-log.txt")));check(!known(null));
  System.out.println("Selection: shortcut profile allowlist, busy and write-failure guards, process restart, stale log rejection PASS");
 }
}
'''.replace("METHODS", methods).replace("HAS_SELECTION", has_selection).replace("KNOWN", known)
    jdk = Path(os.environ.get("JAVA_HOME", "D:/Tools/Java/jdk-17.0.21.9-hotspot"))
    with tempfile.TemporaryDirectory(prefix="game-selection-", dir=ROOT / "build") as temp:
        work = Path(temp)
        file = work / "SelectionCheck.java"
        file.write_text(harness, encoding="utf-8")
        subprocess.run([str(jdk / "bin/javac.exe"), "-encoding", "UTF-8", str(file)], check=True)
        subprocess.run([str(jdk / "bin/java.exe"), "-cp", str(work), "SelectionCheck"], check=True)


if __name__ == "__main__":
    main()
