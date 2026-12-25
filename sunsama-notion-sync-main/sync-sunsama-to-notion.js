// === FILE: sync-sunsama-to-notion.js ===
import dotenv from "dotenv";
dotenv.config();

import fetch from "node-fetch";
import { Client as NotionClient } from "@notionhq/client";

const NOTION_DB_ID = process.env.NOTION_DB_ID;
const SUNSAMA_TOKEN = process.env.SUNSAMA_TOKEN;
const notion = new NotionClient({ auth: process.env.NOTION_TOKEN });

async function getSunsamaTasks() {
  const res = await fetch("https://api.sunsama.com/api/tasks", {
    headers: { Authorization: `Bearer ${SUNSAMA_TOKEN}` },
  });
  const data = await res.json();
  return data.tasks;
}

async function isAlreadySynced(sunsamaId) {
  const search = await notion.databases.query({
    database_id: NOTION_DB_ID,
    filter: {
      property: "Sunsama Task ID",
      rich_text: { equals: sunsamaId },
    },
  });
  return search.results.length > 0;
}

async function determineStatus(task) {
  if (task.completed) return "Completed";
  if (task.plannedOnDate) return "Scheduled";
  return "Backlog";
}

async function syncToNotion(task) {
  const alreadyExists = await isAlreadySynced(task.id);
  if (alreadyExists) return;

  const status = await determineStatus(task);

  await notion.pages.create({
    parent: { database_id: NOTION_DB_ID },
    properties: {
      Task: { title: [{ text: { content: task.name || "Untitled" } }] },
      "Sunsama Task ID": { rich_text: [{ text: { content: task.id } }] },
      Channel: {
        multi_select: (task.channelNames || []).map((name) => ({ name })),
      },
      Notes: { rich_text: [{ text: { content: task.notes || "" } }] },
      "Needs Sync": { checkbox: false },
      Status: { select: { name: status } },
      Done: { checkbox: task.completed || false },
    },
  });
  console.log(`Synced: ${task.id}`);
}

(async () => {
  const tasks = await getSunsamaTasks();
  for (const task of tasks) {
    await syncToNotion(task);
  }
})();
