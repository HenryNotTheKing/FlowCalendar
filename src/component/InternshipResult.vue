<template>
  <section class="internship-result">
    <header>
      <span v-if="report.demo" class="demo">演示数据</span>
      {{ report.reviewed ? '模型精筛' : '仅采集文字' }} · 近 {{ report.days }} 天
    </header>
    <h3>{{ report.title }}</h3>
    <div class="meta" v-if="report.items.length">
      {{ report.items.length }} {{ report.reviewed ? '个岗位' : '篇笔记，岗位信息待核实' }}
    </div>
    <p v-else>没有找到结果。试试缩短关键词或扩大时间范围。</p>
    <p class="warning" v-for="warning in report.warnings" :key="warning">{{ warning }}</p>
    <details v-for="(item, i) in report.items" :key="item.key" :open="i === 0" class="note">
      <summary>{{ item.title }}</summary>
      <div class="meta">{{ item.date }} · {{ item.status }}</div>
      <p>{{ item.detail }}</p>
      <div class="actions">
        <a v-if="item.url && !report.demo" :href="item.url" target="_blank" rel="noopener noreferrer"
          @click="openSource($event, item.title, report.reviewed ? '' : report.title)">查看原帖 ↗</a>
        <button :disabled="!!busy || report.followed?.includes(i)" @click="persist(i)">
          {{ report.followed?.includes(i) ? '已加入每日待办' : '＋ 今日跟进' }}
        </button>
      </div>
    </details>
    <details class="trace" v-if="report.trace.length">
      <summary>ACPs 协作记录</summary>
      <code v-for="(entry,i) in report.trace" :key="i">{{ entry }}</code>
    </details>
    <p class="warning" role="alert" v-if="error">{{ error }}</p>
    <button v-if="report.items.length" class="save" :disabled="!!busy"
      @click="report.documentId ? openDocument() : persist()">
      <NotebookPen :size="14" />{{ report.documentId ? '打开文档' : '保存到「实习信息」' }}
    </button>
  </section>
</template>

<script setup lang="ts">
import { backend } from '../service/backend';
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { NotebookPen } from 'lucide-vue-next';
import { ChatParams } from '../stores/ChatParams';
import { ProjectParams as Notebook } from '../stores/NoteBook/ProjectParams';
import { ProjectParams as Todos } from '../stores/TodoList/ProjectParams';
import { DocStore } from '../stores/NoteBook/DocumentStore';
import { SideBarParams } from '../stores/NoteBook/SideBarParams';
import type { InternshipReport } from '../service/chatAPI';
import { openSource } from '../service/noteLinks';

const { report } = defineProps<{report: InternshipReport}>();
const router = useRouter();
const busy = ref(false);
const error = ref('');

async function persist(index?: number) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  const action = index === undefined ? 'save' : 'todo/' + index;
  try {
    const response = await fetch(backend + '/api/internships/' + report.id + '/' + action, {method: 'POST'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || '暂时无法保存，请重试。');
    if (index === undefined) {
      report.documentId = data.id;
      await Promise.all([DocStore().fetchDocuments(), Notebook().fetchProjects()]);
    } else {
      report.followed = [...(report.followed || []), index];
      await Todos().init();
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : '请检查后端连接。';
  } finally {
    busy.value = false;
  }
}

async function openDocument() {
  await router.push({name: 'Notebook', query: {documentId: report.documentId}});
  const sidebar = SideBarParams();
  sidebar.resetViews();
  sidebar.isShowPage = true;
  Notebook().activeProjectId = 'internship-catcher';
  const docs = DocStore();
  if (report.documentId && docs.currentDocId !== report.documentId) {
    docs.currentDocId = report.documentId;
    docs.docChanged = !docs.docChanged;
  }
  ChatParams().isChatBoxVisible = false;
}
</script>

<style scoped>
.internship-result {
  --edge: #81938f44;
  width: 100%; min-width: 0; padding: 12px; box-sizing: border-box; text-align: left;
  background: #478b7509; border: 1px solid var(--edge); border-radius: 12px;
  overflow-wrap: anywhere; line-height: 1.6; font-size: 13px; user-select: text;
}
header, .meta, .trace { font-size: 12px; opacity: .82; }
.demo { padding: 2px 6px; border-radius: 4px; background: #dfa83742; }
h3 { font-size: 15px; margin: 6px 0 0; line-height: 1.4; }
p { margin: 6px 0; white-space: pre-wrap; }
.warning { border-left: 2px solid #cc9431; padding-left: 8px; }
details { border-top: 1px solid var(--edge); margin-top: 10px; padding-top: 8px; }
summary { cursor: pointer; font-weight: 600; }
.note p { max-height: 12em; overflow: auto; }
code { display: block; margin-top: 5px; font-size: 11px; }
button, a { color: inherit; cursor: pointer; font: inherit; }
button { background: transparent; border: 1px solid var(--edge); border-radius: 7px; padding: 4px 8px; }
button:disabled { opacity: .65; cursor: default; }
button:hover:not(:disabled) { background-color: #478b7522; }
.actions, .save { display: flex; align-items: center; gap: 6px; }
.actions { font-size: 12px; justify-content: space-between; }
.save { margin-top: 12px; padding: 7px; width: 100%; justify-content: center; background: #186950; color: white; }
.save:hover:not(:disabled) { background-color: #145841; }
</style>
