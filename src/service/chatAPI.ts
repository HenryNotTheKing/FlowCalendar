import { backend } from './backend';
import axios from 'axios';
import { ScheduleStore } from "../stores/Calendar/ScheduleStore";
// 设置axios基础配置


const apiClient = axios.create({
  baseURL: backend + '/api', // Flask后端地址
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

let resume = false;

interface ChatMessage {
  message: string;
  data: number[] | null;
  data_type: string;
  file_name: string;
  thread_id: string;
  is_resume: boolean;
}

export interface InternshipReport {
  id: string;
  title: string;
  days: number;
  reviewed: boolean;
  demo: boolean;
  documentId?: string;
  followed?: number[];
  items: Array<{ key: string; title: string; date: string; status: string; url: string; detail: string }>;
  warnings: string[];
  trace: string[];
}

interface SendMessageOptions extends ChatMessage {
  signal?: AbortSignal;
  onLogin?: () => void;
  onInternships?: (report: InternshipReport) => void;
  onProgress?: (progress: string) => void;
}
/**
 * 发送消息到后端AI助手
 * @param message 用户输入的消息
 * @returns 一个异步迭代器，用于接收流式响应
 */
export async function* sendMessage(message: SendMessageOptions): AsyncGenerator<string, void, unknown> {
  try {
    const {signal, onProgress, onInternships, onLogin, ...payload} = message;
    const useScheduleStore = ScheduleStore();
    // 使用Fetch API处理流式响应
    const response = await fetch(backend + '/api/chat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      signal,
      body: JSON.stringify({...payload, is_resume: resume}),
    });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    if (!response.body) {
      throw new Error('ReadableStream not supported in this browser.');
    }

    // 处理流式响应
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    
    let pending = '';
    while (true) {
      const { done, value } = await reader.read();
      pending += decoder.decode(value, {stream: !done});
      const lines = pending.split('\n');
      pending = done ? '' : lines.pop() || '';
      
      for (const line of lines) {
        if (line.trim()) {
          const data = JSON.parse(line);
          if (data.type === 'login_required') {
            onLogin?.();
            continue;
          }
          if (data.type === 'internships') {
            onInternships?.(data.data);
            continue;
          }
          // 根据数据类型处理
          if (data.type === 'error') {
            yield "抱歉，出错了，请重启软件后重新尝试。" + String(data.data)
            return;
          }
          if (data.type === 'progress') {
            // 调用进度回调函数
            if (onProgress && data.message !== undefined && data.message !== null) {
              onProgress(data.message);
            }
            continue;
          }
          if (data.type === 'text') {
            if (data.message !== undefined && data.message !== null) {
              yield data.message;
            }
          }
          if (data.type === 'new_event') {
            useScheduleStore.addEventFromAi(data.data);
            yield `<p> 已添加新事件:${data.data.title} </p>`;
          }
          if(data.is_resume){
            resume = data.is_resume;
          }else if(data.is_resume === false){
            resume = false;
          }
        }
      }
      if (done) break;
    }
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') throw error;
    throw new Error('网络错误或服务器无响应');
  }
}

/**
 * 中断当前正在进行的流式响应
 * @returns 中断结果
 */
export async function stopStreamResponse(): Promise<boolean> {
  try {
    const response = await apiClient.post('/stop', {});
    resume = false;
    return response.data.success;
  } catch (error) {
    console.error('中断流式响应时出错:', error);
    return false;
  }
}
