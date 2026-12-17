/** 本地安全凭据与持久化媒体库存储封装（视频与字幕始终保留在手机本地）。 */
import * as Crypto from 'expo-crypto';
import { Directory, File, Paths } from 'expo-file-system';
import * as SecureStore from 'expo-secure-store';

import type { AuthSession, LocalMediaEntry } from '../types/models';

const KEY_SESSION = 'cuelearn_auth_session_v1';
const KEY_BASE_URL = 'cuelearn_api_base_url_v1';
export const DEFAULT_API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL || 'http://8.153.177.51:18080';

/** 返回应用持久文档目录下的媒体子目录，不存在时自动创建。 */
function ensureMediaDir(): Directory {
  const dir = new Directory(Paths.document, 'cuelearn-media');
  dir.create({ intermediates: true, idempotent: true });
  return dir;
}

/** 按登录账号隔离本地媒体库索引文件路径。 */
function getLibraryIndexFile(userId: string): File {
  const safeId = userId.replace(/[^a-zA-Z0-9_-]/g, '_') || 'anon';
  return new File(ensureMediaDir(), `library_${safeId}.json`);
}

/** 读取安全存储中的登录会话。 */
export async function loadSession(): Promise<AuthSession | null> {
  const raw = await SecureStore.getItemAsync(KEY_SESSION);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthSession;
  } catch {
    return null;
  }
}

/** 持久化登录会话。 */
export async function saveSession(session: AuthSession): Promise<void> {
  await SecureStore.setItemAsync(KEY_SESSION, JSON.stringify(session));
}

/** 退出登录时清除安全存储中的会话。 */
export async function clearSession(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY_SESSION);
}

/** 读取云端服务入口地址（默认指向上海 ECS 统一端口 18080）。 */
export async function loadApiBaseUrl(): Promise<string> {
  const saved = await SecureStore.getItemAsync(KEY_BASE_URL);
  return saved && saved.trim() ? saved.trim().replace(/\/+$/, '') : DEFAULT_API_BASE_URL;
}

/** 保存自定义服务入口地址。 */
export async function saveApiBaseUrl(url: string): Promise<string> {
  const cleaned = url.trim().replace(/\/+$/, '');
  await SecureStore.setItemAsync(KEY_BASE_URL, cleaned);
  return cleaned;
}

/** 读取当前账号在手机本地已导入的视频资料列表。 */
export async function loadLocalMediaList(userId: string): Promise<LocalMediaEntry[]> {
  const indexFile = getLibraryIndexFile(userId);
  if (!indexFile.exists) return [];
  try {
    const raw = await indexFile.text();
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as LocalMediaEntry[]) : [];
  } catch {
    return [];
  }
}

/** 保存当前账号的本地视频资料列表。 */
export async function saveLocalMediaList(userId: string, list: LocalMediaEntry[]): Promise<void> {
  const indexFile = getLibraryIndexFile(userId);
  indexFile.write(JSON.stringify(list, null, 2));
}

/** 将系统文件选择器选中的视频复制到应用持久目录，确保重启 App 后仍可稳定播放。 */
export async function persistPickedVideo(
  userId: string,
  sourceUri: string,
  originalName: string,
  fileSize?: number
): Promise<LocalMediaEntry> {
  const mediaDir = ensureMediaDir();
  const safeName = originalName.replace(/[^\w.\-\u4e00-\u9fa5]/g, '_');
  const mediaKey = await Crypto.digestStringAsync(
    Crypto.CryptoDigestAlgorithm.SHA256,
    `${originalName}:${fileSize ?? 0}`
  );
  const shortKey = mediaKey.slice(0, 12);
  const destFile = new File(mediaDir, `vid_${shortKey}_${safeName}`);
  if (destFile.exists) {
    destFile.delete();
  }
  const srcFile = new File(sourceUri);
  await srcFile.copy(destFile);

  const existing = await loadLocalMediaList(userId);
  const title = originalName.replace(/\.[^.]+$/, '');
  const prev = existing.find((item) => item.mediaKey === mediaKey);
  const entry: LocalMediaEntry = {
    mediaKey,
    title,
    videoUri: destFile.uri,
    subtitleUri: prev?.subtitleUri,
    subtitleHash: prev?.subtitleHash ?? '',
    lastPositionSeconds: prev?.lastPositionSeconds ?? 0,
    durationSeconds: prev?.durationSeconds ?? 0,
    importedAt: new Date().toISOString(),
  };
  const updated = [entry, ...existing.filter((item) => item.mediaKey !== mediaKey)];
  await saveLocalMediaList(userId, updated);
  return entry;
}

/** 将选中的 SRT/VTT 字幕文件持久化关联到指定视频，返回字幕文本与哈希。 */
export async function persistSubtitleForMedia(
  userId: string,
  mediaKey: string,
  sourceUri: string,
  originalName: string
): Promise<{ subtitleUri: string; subtitleText: string; subtitleHash: string }> {
  const mediaDir = ensureMediaDir();
  const safeName = originalName.replace(/[^\w.\-\u4e00-\u9fa5]/g, '_');
  const destFile = new File(mediaDir, `sub_${mediaKey.slice(0, 12)}_${safeName}`);
  if (destFile.exists) {
    destFile.delete();
  }
  const srcFile = new File(sourceUri);
  await srcFile.copy(destFile);
  const subtitleText = await destFile.text();
  const subtitleHash = await Crypto.digestStringAsync(
    Crypto.CryptoDigestAlgorithm.SHA256,
    subtitleText
  );

  const list = await loadLocalMediaList(userId);
  const next = list.map((item) =>
    item.mediaKey === mediaKey
      ? { ...item, subtitleUri: destFile.uri, subtitleHash }
      : item
  );
  await saveLocalMediaList(userId, next);
  return { subtitleUri: destFile.uri, subtitleText, subtitleHash };
}

/** 读取已持久化的本地字幕文本。 */
export async function readLocalSubtitleText(subtitleUri?: string): Promise<string> {
  if (!subtitleUri) return '';
  const f = new File(subtitleUri);
  if (!f.exists) return '';
  return await f.text();
}

/** 更新某本地视频的最近播放进度与总时长。 */
export async function updateMediaProgress(
  userId: string,
  mediaKey: string,
  lastPositionSeconds: number,
  durationSeconds: number
): Promise<void> {
  const list = await loadLocalMediaList(userId);
  const next = list.map((item) =>
    item.mediaKey === mediaKey
      ? {
          ...item,
          lastPositionSeconds,
          durationSeconds: durationSeconds > 0 ? durationSeconds : item.durationSeconds,
        }
      : item
  );
  await saveLocalMediaList(userId, next);
}
