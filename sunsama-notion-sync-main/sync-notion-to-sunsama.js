// === FILE: sync-notion-to-sunsama.js ===
import dotenv from "dotenv";
dotenv.config();

import fetch from "node-fetch";
import { Client as NotionClient } from "@notionhq/client";

const NOTION_DB_ID = process.env.NOTION_DB_ID;
const SUNSAMA_TOKEN = process.env.SUNSAMA_TOKEN;
const notion = new NotionClient({ auth: process.env.NOTION_TOKEN });

async function updateSunsamaTask(taskId, updates) {
  const res = await fetch("https://api.sunsama.com/api/graphql", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${SUNSAMA_TOKEN}`,
    },
    body: JSON.stringify({
      query: `mutation { updateTask(input: {
        id: "${taskId}",
        name: "${updates.name}",
        notes: "${updates.notes}",
        channelNames: ${JSON.stringify(updates.channelNames)}
      }) { task { id name } } }`,
    }),
  });
  return res.json();
}

(async () => {
  const pages = await notion.databases.query({
    database_id: NOTION_DB_ID,
    filter: {
      property: "Needs Sync",
      checkbox: { equals: true },
    },
  });

  for (const page of pages.results) {
    const props = page.properties;
    const taskId = props["Sunsama Task ID"].rich_text[0].text.content;
    const name = props["Task"].title[0].text.content;
    const notes = props["Notes"].rich_text[0]?.text?.content || "";
    const channelNames = (props["Channel"].multi_select || []).map((c) => c.name);

    await updateSunsamaTask(taskId, { name, notes, channelNames });
    await notion.pages.update({
      page_id: page.id,
      properties: { "Needs Sync": { checkbox: false } },
    });
    console.log(`Updated Sunsama task: ${taskId}`);
  }
})();