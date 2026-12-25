import { Client } from "@notionhq/client";
import dotenv from "dotenv";
dotenv.config();

const notion = new Client({ auth: process.env.NOTION_TOKEN });

const parentPageId = process.env.NOTION_PARENT_PAGE_ID;

if (!parentPageId) {
  throw new Error("NOTION_PARENT_PAGE_ID is required");
}

async function createDatabase() {
  const response = await notion.databases.create({
    parent: { page_id: parentPageId },
    title: [{ type: "text", text: { content: "Sunsama Backlog Sync" } }],
    properties: {
      Task: { title: {} },
      "Sunsama Task ID": { rich_text: {} },
      Channel: { multi_select: {} },
      Notes: { rich_text: {} },
      "Needs Sync": { checkbox: {} },
      Status: {
        select: {
          options: [
            { name: "Backlog", color: "default" },
            { name: "Scheduled", color: "yellow" },
            { name: "Completed", color: "green" }
          ],
        },
      },
      Done: { checkbox: {} },
    },
  });

  console.log("✅ Created database:", response.id);
}

createDatabase().catch(console.error);
