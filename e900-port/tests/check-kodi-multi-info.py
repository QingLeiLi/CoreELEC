#!/usr/bin/env python3
"""Exercise Kodi's patched GUI condition table against pinned source."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent/'coreelec-audit'))
paths = ['xbmc/GUIInfoManager.cpp', 'xbmc/GUIInfoManager.h']
fixtures = {row['path']: row for row in json.loads((PORT/'tests/source-fixtures.json').read_text())
            if row['repo'] == 'CoreELEC/xbmc'}
with tempfile.TemporaryDirectory(prefix='e900-kodi-multi-info-src-') as temp:
    root = Path(temp)
    (root/'xbmc').mkdir()
    subprocess.run(['git', 'init', '--quiet'], cwd=root, check=True)
    for name in paths:
        data = (AUDIT/'sources'/name.replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == fixtures[name]['sha256']
        (root/name).write_bytes(data)
    for patch in sorted((PORT/'patches/kodi').glob('*.patch')):
        subprocess.run(['git', 'apply', '--include=xbmc/GUIInfoManager.*', str(patch)],
                       cwd=root, check=True)
    source, header = ((root/name).read_text() for name in paths)
start = source.index('int CGUIInfoManager::AddMultiInfo(')
end = source.index('bool CGUIInfoManager::GetItemInt(', start)
table = source[start:end]
assert source.count('m_multiInfo[') == table.count('m_multiInfo[') == 2
start = header.index('  mutable CCriticalSection m_multiInfoLock;')
end = header.index('\n\n', start)
members = header[start:end].replace('KODI::GUILIB::GUIINFO::', '')
check = r'''
#include <atomic>
#include <cassert>
#include <deque>
#include <mutex>
#include <string>
#include <thread>

constexpr int MULTI_INFO_START = 100;
constexpr int MULTI_INFO_END = 800;
constexpr int LISTITEM_START = 900;
constexpr int LISTITEM_END = 1000;
constexpr int LOGERROR = 1;
using CCriticalSection = std::recursive_mutex;
struct CGUIInfo
{
  int m_info;
  std::string arg;
  bool operator==(const CGUIInfo& rhs) const { return m_info == rhs.m_info && arg == rhs.arg; }
};
struct CLog
{
  template<typename... T> static void Log(T&&...) {}
};
class CGUIInfoManager
{
''' + members + r'''
public:
  int AddMultiInfo(const CGUIInfo&);
  const CGUIInfo* GetMultiInfo(int id) const;
  int ResolveMultiInfo(int info) const;
  bool IsListItemInfo(int info) const;
};
''' + table + r'''
int main()
{
  CGUIInfoManager manager;
  assert(!manager.GetMultiInfo(MULTI_INFO_START));
  assert(!manager.GetMultiInfo(MULTI_INFO_START - 1));
  assert(!manager.GetMultiInfo(MULTI_INFO_END + 1));
  assert(!manager.IsListItemInfo(MULTI_INFO_START));
  assert(!manager.ResolveMultiInfo(MULTI_INFO_START));
  const int first = manager.AddMultiInfo({LISTITEM_START, std::string(50, 'a')});
  const auto* first_entry = manager.GetMultiInfo(first);
  assert(first == MULTI_INFO_START && first_entry);
  const int nested = manager.AddMultiInfo({first, ""});
  assert(manager.IsListItemInfo(nested) && manager.ResolveMultiInfo(nested) == first);

  std::atomic<unsigned int> published{0};
  std::atomic<bool> proceed{false};
  std::atomic<int> duplicate[2];
  std::thread writers[2];
  for (int worker = 0; worker < 2; ++worker)
  {
    writers[worker] = std::thread([&, worker] {
      while (!proceed.load())
        std::this_thread::yield();
      duplicate[worker] = manager.AddMultiInfo({LISTITEM_START, "shared"});
      for (int i = 0; i < 250; ++i)
      {
        const auto id = manager.AddMultiInfo({LISTITEM_START, std::to_string(i) + ":" + std::to_string(worker)});
        assert(id > nested && manager.IsListItemInfo(id));
        ++published;
      }
    });
  }
  proceed = true;
  while (published < 500)
  {
    assert(manager.GetMultiInfo(first) == first_entry);
    assert(first_entry->arg == std::string(50, 'a'));
    assert(manager.ResolveMultiInfo(nested) == first);
  }
  for (auto& writer : writers)
    writer.join();
  assert(duplicate[0] == duplicate[1]);

  int count = 503;
  while (manager.AddMultiInfo({LISTITEM_START, std::to_string(count)}))
    ++count;
  assert(count == MULTI_INFO_END - MULTI_INFO_START + 1);
  assert(manager.AddMultiInfo(*first_entry) == first);
  assert(manager.GetMultiInfo(first) == first_entry);
  assert(!manager.GetMultiInfo(MULTI_INFO_END + 1));
}
'''
with tempfile.TemporaryDirectory(prefix='e900-kodi-multi-info-') as temp:
    path = Path(temp)/'table.cpp'
    path.write_text(check)
    subprocess.run(['c++','-std=c++17','-pthread','-Wall','-Wextra','-Werror',str(path),'-o',str(path.with_suffix(''))],check=True)
    subprocess.run([str(path.with_suffix(''))],check=True)
print('PASS: concurrent multi-info insertion and lookup, stable entries, nested conditions and ID exhaustion')
