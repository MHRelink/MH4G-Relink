#!/usr/bin/env python3
"""Check PC/Android region and import methods with synthetic files; no Android SDK or game data."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/com/mh4u/port"


def block(source, signature):
    """Take the actual method/class body; the selected bodies have balanced literal braces."""
    start = source.index(signature)
    opening = source.index("{", start)
    depth, end = 1, opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def java_checks(work, flavor):
    src = {n: (JAVA / (n + ".java")).read_text(encoding="utf-8")
           for n in ("SaveFolder", "SaveActivity", "ImportActivity", "DlcImport", "ExtraImportActivity", "GameFolderActivity")}
    selections = {
        "SaveFolder": ["static File sdmc(", "static File dataDir(", "static File extDir(", "static String gameTitle("],
        "SaveActivity": ["private String gameName(", "private String problem("],
        "ImportActivity": ["private static boolean isTitle(", "private boolean isOurs(",
                           "private static boolean isModRoot(", "private static File child(",
                           "private File findGameFolders(", "private File findRoot(", "private int rank("],
        "DlcImport": ["static final class Title", "static final class Content", "private String why(", "void check("],
        "ExtraImportActivity": ["private static List<File> questsIn(", "private static String titleOf(", "private static Found find("],
        "GameFolderActivity": ["private File titleIn(File dir)", "private static File titleIn(",
                               "private static boolean isModRoot(", "private File modRootIn(", "private static File gameFoldersIn("],
    }
    bodies = {n: "\n".join(block(src[n], s) for s in signatures) for n, signatures in selections.items()}
    titles = src["SaveFolder"].split("static final String[] TITLES = ", 1)[1].split(";", 1)[0]
    code = r'''package com.mh4u.port;
import java.io.*; import java.nio.file.*; import java.util.*; import java.util.regex.*;
public class RegionFilesCheck {
  static File root;
  static class Context { File getFilesDir() { return root; } }
  static class AppHome { static File privateRoot(Context c) { return c.getFilesDir(); } }
  static class SaveFolder {
    static final String ZEROS = "00000000000000000000000000000000";
    static final String[] TITLES = TITLES_VALUE;
    static File active(Context c) { return new File(root, "user"); }
    SAVEFOLDER_BODY
  }
  static class SaveActivity extends Context {
    String game = GameProfile.SAVE_TITLE; boolean es;
    static final String EUR="00126100", JPN="0011d700";
    static final int SYSTEM_SIZE=512, USER_SIZE=81408;
    static class Source { File data; String title; }
    static boolean inUse(File f) { return false; }
    static File saveDir(Context c, String t) { return SaveFolder.dataDir(SaveFolder.active(c), t); }
    SAVEACTIVITY_BODY
  }
  static class ImportActivity {
    String title=GameProfile.TITLE.toLowerCase(Locale.ROOT), update="0004000E"+GameProfile.SAVE_TITLE;
    static final String[] ROMFS_TOP={"data", "eng", "fre", "ger", "ita", "spa", "jpn"};
    IMPORTACTIVITY_BODY
  }
  static class DlcImport {
    boolean es; String t(String esText, String en) { return es ? esText : en; }
    DLCIMPORT_BODY
  }
  static class ExtraImportActivity {
    static final Pattern QUEST=Pattern.compile("quest[0-9]{1,2}");
    static class Found { List<File> quests=new ArrayList<>(); File from; String title; }
    EXTRAIMPORTACTIVITY_BODY
  }
  static class GameFolderActivity {
    String modTitle() { return GameProfile.TITLE; }
    GAMEFOLDERACTIVITY_BODY
  }
  static void check(boolean ok) { if (!ok) throw new AssertionError(); }
  static File sized(File f, int n) throws Exception { f.getParentFile().mkdirs(); try(RandomAccessFile r=new RandomAccessFile(f,"rw")){r.setLength(n);} return f; }
  static void program(long id) throws Exception { File f=sized(new File(root,"game/exheader.bin"),0x208); try(RandomAccessFile r=new RandomAccessFile(f,"rw")){r.seek(0x200); for(int i=0;i<8;i++)r.write((int)(id >>> (8*i)));} }
  public static void main(String[] args) throws Exception {
    root=new File(args[0]); Context c=new Context();String own=GameProfile.SAVE_TITLE, foreign=own.equals("0011d700")?"00126300":"0011d700";
    String ownBase=GameProfile.TITLE,ownUpdate="0004000E"+own,foreignBase="00040000"+foreign;
    sized(new File(SaveFolder.dataDir(SaveFolder.active(c),own),"system"),512);
    check(SaveFolder.gameTitle(c).equals(own));
    for(String t : SaveFolder.TITLES){ program(Long.parseUnsignedLong("00040000"+t,16)); check(SaveFolder.gameTitle(c).equals(t)); }
    program(Long.parseUnsignedLong(ownUpdate,16)); check(SaveFolder.gameTitle(c).equals(own));
    program(Long.parseUnsignedLong(foreignBase,16)); check(SaveFolder.gameTitle(c).equals(own));
    program(0x0004000000000001L); check(SaveFolder.gameTitle(c).equals(own));
    program(0x000400020011D700L); check(SaveFolder.gameTitle(c).equals(own));
    check(SaveFolder.extDir(root,"0011d700").getName().equals("000011D7"));
    check(SaveFolder.extDir(root,"00126100").getName().equals("00001261"));
    SaveActivity save=new SaveActivity(); SaveActivity.Source s=new SaveActivity.Source(); s.data=new File(root,"import");s.title=own;
    Map<String,File> files=new HashMap<>(); files.put("system",sized(new File(s.data,"system"),512)); files.put("user1",sized(new File(s.data,"user1"),81408));
    check(save.problem(s,files)==null); s.title=foreign;check(save.problem(s,files)!=null);s.title=own;
    sized(files.get("system"),511);check(save.problem(s,files)!=null);sized(files.get("system"),512);sized(files.get("user1"),1);check(save.problem(s,files)!=null);
    ImportActivity mods=new ImportActivity(); File pack=new File(root,"mods");
    File otherMod=new File(pack,foreignBase+"/romfs"), ownMod=new File(pack,ownBase+"/romfs");otherMod.mkdirs();ownMod.mkdirs();
    check(mods.findRoot(pack,0).equals(ownMod.getParentFile()));check(mods.findRoot(otherMod.getParentFile(),0)==null);
    check(mods.isOurs(ownUpdate));check(!mods.isOurs(foreignBase));
    check(mods.rank(ownBase)<mods.rank(ownUpdate));
    GameFolderActivity sync=new GameFolderActivity();
    for(String id:new String[]{foreignBase,"0004000E"+foreign}) {
      File foreignTree=new File(root,"sync/"+id+"/wrapped/"+id+"/data");foreignTree.mkdirs();File named=foreignTree.getParentFile().getParentFile();
      check(sync.modRootIn(named,0)==null&&GameFolderActivity.gameFoldersIn(named,0)==null);
    }
    File bare=new File(root,"sync/bare/wrapped/data");bare.mkdirs();check(GameFolderActivity.gameFoldersIn(bare.getParentFile().getParentFile(),0).equals(bare.getParentFile()));
    File ownSync=new File(root,"sync/own/"+ownBase+"/data");ownSync.mkdirs();check(sync.modRootIn(ownSync.getParentFile().getParentFile(),0).equals(ownSync.getParentFile()));
    DlcImport dlc=new DlcImport();DlcImport.Title title=new DlcImport.Title();title.titleId=Long.parseUnsignedLong("0004008C"+own,16);title.contents.add(new DlcImport.Content());
    dlc.check(title,own);check(title.problem==null);dlc.check(title,foreign);check(title.problem!=null);
    title.contents.get(0).state="encrypted";dlc.check(title,own);check(title.problem!=null);
    title.contents.get(0).state=null;title.titleId=Long.parseUnsignedLong("0004008C"+foreign,16);dlc.check(title,own);check(title.problem!=null);
    title.titleId=0x0004008C00000001L;dlc.check(title,own);check(title.problem!=null);
    String ownExt=String.format("%08x",Long.parseLong(own,16)>>>8),foreignExt=String.format("%08x",Long.parseLong(foreign,16)>>>8);
    File quests=sized(new File(root,"quests/sdmc/Nintendo 3DS/a/b/extdata/00000000/"+ownExt+"/user/quest1"),10);
    File otherQuests=new File(root,"quests/sdmc/Nintendo 3DS/a/b/extdata/00000000/"+foreignExt+"/user");
    for(int i=1;i<=3;i++)sized(new File(otherQuests,"quest"+i),10);
    ExtraImportActivity.Found found=ExtraImportActivity.find(new File(root,"quests"),0,own);check(found!=null&&found.title.equals(own)&&found.quests.contains(quests));
    found=ExtraImportActivity.find(otherQuests,0,own);check(found.title.equals(foreign));
    File backup=new File(root,"quest-backups");sized(new File(backup,ownExt+"/user/quest1"),10);sized(new File(backup,foreignExt+"/user/quest1"),10);
    check(ExtraImportActivity.find(backup,0,own).title.equals(own));
    File foreignOnly=new File(root,"foreign-only");sized(new File(foreignOnly,foreignExt+"/user/quest1"),10);check(ExtraImportActivity.find(foreignOnly,0,own)==null);
    File unknown=new File(root,"quest-unknown");sized(new File(unknown,"quest1"),10);check(ExtraImportActivity.find(unknown,0,own).title==null);
    System.out.println(GameProfile.NAME+" Android region/import checks passed");
  }
}'''.replace("TITLES_VALUE", titles)
    for n in sorted(bodies, key=len, reverse=True):
        code = code.replace(n.upper() + "_BODY", bodies[n])
    work = work / flavor
    work.mkdir()
    target = work / "RegionFilesCheck.java"
    target.write_text(code, encoding="utf-8")
    policy = ROOT / "android/app/src" / flavor / "java/com/mh4u/port/GameProfile.java"
    dump_check = ROOT / "scripts/testdata/DumpProfileCheck.java"
    locale = work / "LauncherLocale.java"
    locale.write_text("package com.mh4u.port; final class LauncherLocale { "
                      "static String text(String en) { return en; } "
                      "static String text(String en, String es) { return en; } }", encoding="utf-8")
    subprocess.run(["javac", "-encoding", "UTF-8", "-d", str(work), str(policy), str(locale), str(JAVA / "Dump.java"), str(dump_check), str(target)], check=True)
    for main in ("RegionFilesCheck", "DumpProfileCheck"):
        subprocess.run(["java", "-cp", str(work), "com.mh4u.port." + main, str(work / main)], check=True)


def pc_checks(work):
    source = (ROOT / "app_native/pc/pc_files.cpp").read_text(encoding="utf-8")
    signatures = ["std::string ExtId(", "std::string GameTitle(", "std::string ModTitle(",
                  "bool IsTitle(", "bool IsOurs(", "std::vector<fs::path> Kids(", "fs::path Child(",
                  "bool IsModRoot(", "fs::path FindGameFolders(", "int Rank(", "fs::path FindRoot(",
                  "fs::path ModRootIn(", "std::string QuestTitleOf(", "bool IsDir(", "fs::file_time_type TimeOf(",
                  "bool IsQuest(", "std::vector<fs::path> QuestsIn(", "bool FindQuests(",
                  "std::string GameName(", "std::string Problem(", "void CheckDlc("]
    titles = source.split("const char* const TITLES[] = ", 1)[1].split(";", 1)[0]
    code = r'''#include <algorithm>
#include <cassert>
#include <cctype>
#include <cstdio>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <map>
#include <string>
#include <vector>
#define MH4U_PC_CODE_ID "1111111111111111"
#define MH4G_PC_CODE_ID "2222222222222222"
#include "pc_profile.h"
namespace fs=std::filesystem;
const char* const TITLES[]=TITLES_VALUE;
const char* const ROMFS_TOP[]={"data","eng","fre","ger","ita","spa","jpn"};
fs::path root; uint64_t program=0; constexpr uint64_t kSystemSize=512,kUserSize=81408;
uint64_t ProgramId(){return program;} fs::path SaveRoot(){return root;}
fs::path DataDir(const fs::path& r,const std::string& t){return r/t;}
bool IsFile(const fs::path& p){return fs::is_regular_file(p);} bool InUse(const fs::path&){return false;}
std::string Lower(std::string s){for(char& c:s)c=static_cast<char>(std::tolower(static_cast<unsigned char>(c)));return s;}
std::string Name(const fs::path& p){return p.filename().string();} uint64_t SizeOf(const fs::path& p){return fs::file_size(p);}
struct Source{fs::path data;std::string title;};
struct Quests{std::vector<fs::path> files;std::string title;fs::path from;};
struct Content{std::string state;};
struct Title{std::string low,problem;std::vector<Content> contents;int readable=0;std::string Low()const{return low;}std::string Id()const{return low;}};
std::string Why(const std::string& s,bool){return s;}
METHODS
void sized(const fs::path& p,uint64_t n){fs::create_directories(p.parent_path());std::ofstream(p).close();fs::resize_file(p,n);}
int main(int argc,char** argv){
 assert(pc_select_profile("mh4g"));
 root=argv[1];sized(DataDir(root,"0011d700")/"system",512);assert(GameTitle()=="0011d700");
 for(const char* t:TITLES){assert(pc_select_profile(std::string(t)=="0011d700"?"mh4g":"mh4u"));program=std::stoull(std::string("00040000")+t,nullptr,16);assert(GameTitle()==t);}
 assert(pc_select_profile("mh4g"));
 program=0x0004000E0011D700ull;assert(GameTitle()=="0011d700");
 assert(ExtId("0011d700")=="000011D7"&&ExtId("00126100")=="00001261");
 assert(IsOurs("0004000E0011D700")&&!IsOurs("0004000000126300"));assert(Rank("000400000011D700")<Rank("0004000E0011D700"));
 auto pack=root/"mods",jpn=pack/"000400000011D700",usa=pack/"0004000000126300";fs::create_directories(jpn/"romfs");fs::create_directories(usa/"romfs");
 assert(FindRoot(pack,0)==jpn&&FindRoot(usa,0).empty()&&ModRootIn(usa,0).empty());
 assert(pc_select_profile("mh4u"));program=0x0004000000126300ull;assert(FindRoot(pack,0)==usa);program=0x0004000000126100ull;assert(FindRoot(pack,0).empty());assert(pc_select_profile("mh4g"));program=0x000400000011D700ull;
 assert(QuestTitleOf(root/"000011D7"/"user")=="0011d700");
 auto quests=root/"quests",jpnQuests=quests/"sdmc/Nintendo 3DS/a/b/extdata/00000000/000011D7/user",usaQuests=quests/"sdmc/Nintendo 3DS/a/b/extdata/00000000/00001263/user";
 sized(jpnQuests/"quest1",10);for(int i=1;i<=3;i++)sized(usaQuests/("quest"+std::to_string(i)),10);Quests q;
 assert(FindQuests(quests,0,"0011d700",&q)&&q.title=="0011d700"&&q.files.size()==1);
 assert(FindQuests(quests,0,"00126300",&q)&&q.title=="00126300"&&q.files.size()==3);
 assert(FindQuests(usaQuests,0,"0011d700",&q)&&q.title=="00126300");
 auto backup=root/"quest-backups";sized(backup/"000011D7/user/quest1",10);sized(backup/"00001263/user/quest1",10);
 assert(FindQuests(backup,0,"0011d700",&q)&&q.title=="0011d700");
 assert(FindQuests(backup,0,"00126300",&q)&&q.title=="00126300");
 auto unknown=root/"quest-unknown";sized(unknown/"quest1",10);assert(FindQuests(unknown,0,"0011d700",&q)&&q.title.empty());
 Source s{root/"incoming","0011d700"};std::map<std::string,fs::path> files{{"system",s.data/"system"},{"user1",s.data/"user1"}};
 sized(files["system"],512);sized(files["user1"],81408);assert(Problem(s,files,"0011d700",false).empty());assert(!Problem(s,files,"00126300",false).empty());
 sized(files["system"],511);assert(!Problem(s,files,"0011d700",false).empty());sized(files["system"],512);sized(files["user1"],1);assert(!Problem(s,files,"0011d700",false).empty());
 Title dlc;dlc.low="0011d700";dlc.contents.push_back({});CheckDlc(dlc,"0011d700",false);assert(dlc.problem.empty());CheckDlc(dlc,"00126300",false);assert(dlc.problem.find("Japanese")!=std::string::npos);
 dlc.contents[0].state="encrypted";CheckDlc(dlc,"0011d700",false);assert(!dlc.problem.empty());
 assert(pc_select_profile("mh4u"));program=0x0004000000000001ull;assert(GameTitle()=="00126300");assert(ModTitle()=="0004000000126300");
 program=0x000400020011D700ull;assert(GameTitle()=="00126300");
 assert(pc_select_profile("mh4g"));assert(GameTitle()=="0011d700");
 std::puts("PC region/import checks passed");
}'''.replace("TITLES_VALUE", titles).replace("METHODS", "\n".join(block(source, s) for s in signatures))
    target = work / "pc_region_check.cpp"
    target.write_text(code, encoding="utf-8")
    compiler = os.environ.get("CXX") or shutil.which("clang++") or shutil.which("g++")
    if not compiler:
        raise SystemExit("Set CXX to the existing C++ compiler.")
    executable = work / ("pc_region_check.exe" if os.name == "nt" else "pc_region_check")
    subprocess.run([compiler, "-std=c++20", "-I", str(ROOT / "app_native/pc"), str(target), "-o", str(executable)], check=True)
    subprocess.run([str(executable), str(work / "pc-files")], check=True)


if __name__ == "__main__":
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="jpn-files-test-", dir=build) as temporary:
        work = Path(temporary)
        for flavor in ("mh4u", "mh4g"):
            java_checks(work, flavor)
        pc_checks(work)
