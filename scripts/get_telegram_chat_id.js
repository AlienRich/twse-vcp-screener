#!/usr/bin/env node
/**
 * 簡易小工具：輸入 Bot Token 或讀取 .env 中的 TELEGRAM_BOT_TOKEN，
 * 自動查詢最近加入的群組與對話 Chat ID。
 */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ENV_PATH = path.join(__dirname, '..', '.env');

let token = process.argv[2];
if (!token && fs.existsSync(ENV_PATH)) {
  const match = fs.readFileSync(ENV_PATH, 'utf-8').match(/TELEGRAM_BOT_TOKEN=["']?([^"'\n\r]+)["']?/);
  if (match) token = match[1];
}

if (!token) {
  console.log('用法: node scripts/get_telegram_chat_id.js <YOUR_BOT_TOKEN>');
  process.exit(1);
}

async function main() {
  console.log(`[INFO] 正在查詢 Bot 最近的對話更新...`);
  try {
    const res = await fetch(`https://api.telegram.org/bot${token}/getUpdates`);
    const json = await res.json();
    if (!json.ok) {
      console.error('[ERROR] API 回傳失敗:', json);
      return;
    }

    if (json.result.length === 0) {
      console.log('\n[提示] 目前沒有收到任何更新！');
      console.log('請先執行以下操作之一：');
      console.log('1. 將 Bot 加入「RichMan0731-AutoBot」群組');
      console.log('2. 在群組內發送任意一條訊息（例如：/start 或 hello）');
      console.log('3. 再次執行本指令即可看到 Chat ID！\n');
      return;
    }

    console.log('\n================ 最近偵測到的對話清單 ================');
    const seen = new Set();
    for (const update of json.result) {
      const msg = update.message || update.channel_post || update.my_chat_member;
      if (msg && msg.chat) {
        const id = msg.chat.id;
        if (!seen.has(id)) {
          seen.add(id);
          console.log(`群組/對話名稱 : ${msg.chat.title || msg.chat.first_name || '私聊'}`);
          console.log(`Chat ID        : ${id}`);
          console.log(`類型           : ${msg.chat.type}`);
          console.log('----------------------------------------------------');
        }
      }
    }
    console.log('請將對應群組的 Chat ID 填入 .env 的 TELEGRAM_CHAT_ID。\n');
  } catch (err) {
    console.error('[ERROR] 查詢失敗:', err.message);
  }
}

main();
