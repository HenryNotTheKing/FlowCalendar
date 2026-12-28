import { app, BrowserWindow, ipcMain, dialog, shell } from 'electron'
import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process'
import { createInterface } from 'node:readline'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import fs from 'fs'

//const require = createRequire(import.meta.url)
const __dirname = path.dirname(fileURLToPath(import.meta.url))
// The built directory structure
//
// ├─┬─┬ dist
// │ │ └── index.html
// │ │
// │ ├─┬ dist-electron
// │ │ ├── main.js
// │ │ └── preload.mjs
// │
process.env.APP_ROOT = path.join(__dirname, '..')

// 🚧 Use ['ENV_NAME'] avoid vite:define plugin - Vite@2.x
export const VITE_DEV_SERVER_URL = process.env['VITE_DEV_SERVER_URL']
export const MAIN_DIST = path.join(process.env.APP_ROOT, 'dist-electron')
export const RENDERER_DIST = path.join(process.env.APP_ROOT, 'dist')

process.env.VITE_PUBLIC = VITE_DEV_SERVER_URL ? path.join(process.env.APP_ROOT, 'public') : RENDERER_DIST

let win: BrowserWindow | null

let backend: ChildProcessWithoutNullStreams | undefined
let origin = ''
let quitting = false

function startBackend(): Promise<string> {
  const resources = process.resourcesPath
  const child = spawn(path.join(resources, 'runtime', 'python.exe'),
    ['-B', path.join(resources, 'backend', 'desktop.py')], {
      cwd: app.getPath('userData'), windowsHide: true,
      env: { ...process.env, FLOW_WEB_DIST: path.join(resources, 'web'), PYTHONUTF8: '1', PYTHONDONTWRITEBYTECODE: '1' },
    })
  backend = child
  child.stderr.pipe(process.stderr)
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('本地服务启动超时')), 60000)
    child.once('error', reject)
    child.once('exit', () => {
      clearTimeout(timeout)
      if (quitting) return
      if (origin) {
        dialog.showErrorBox('FlowCalendar', '本地服务已退出，请重新启动应用。')
        app.quit()
      } else reject(new Error('本地服务启动失败，请检查安装文件。'))
    })
    createInterface({ input: child.stdout }).on('line', line => {
      const match = line.match(/^FLOW_READY (http:\/\/127\.0\.0\.1:\d+)$/)
      if (match) {
        clearTimeout(timeout)
        resolve(match[1])
      }
    })
  })
}

app.on('before-quit', () => {
  quitting = true
  backend?.stdin.end()
})

ipcMain.handle('open-internship', async (event, { id, title, query }) => {
  if (event.sender !== win?.webContents || !/^[a-f0-9]{24}$/.test(id)) return '无效的笔记。'
  const api = VITE_DEV_SERVER_URL ? 'http://127.0.0.1:5000' : origin
  try {
    const response = await fetch(api + '/api/internships/open', {
      method: 'POST', redirect: 'manual', headers: { Origin: origin },
      body: new URLSearchParams({ id, title: String(title).slice(0, 80), query: String(query).slice(0, 80) }),
    })
    if (response.status === 403) return '请先在设置中开启实习抓手。'
    if (response.status !== 303) return '未找到对应笔记，请确认登录状态或重新检索。'
    const url = new URL(response.headers.get('location') || '')
    if (url.origin !== 'https://www.xiaohongshu.com' || url.pathname !== '/explore/' + id) return '原帖地址无效。'
    await shell.openExternal(url.href)
    return ''
  } catch {
    return '无法打开原帖，请稍后再试。'
  }
})

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 800,
    icon: "./resource/Calendar.ico",
    autoHideMenuBar: true,
     webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.resolve(__dirname, "preload.mjs")
    },
    titleBarStyle: "hidden",
    titleBarOverlay: {
      color: "white",
      // 自定义标题栏颜色
      symbolColor: "3D3D3D"
      // 控制按钮颜色
    },
    minWidth: 1e3,
    minHeight: 600,
    useContentSize: true
  });
  // Test active push message to Renderer-process.
  win.webContents.on('did-finish-load', () => {
    win?.webContents.send('main-process-message', (new Date).toLocaleString())
    
  })

  win.webContents.on('will-navigate', (event, url) => {
    if (new URL(url).origin !== origin) event.preventDefault()
  })
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:/.test(url)) void shell.openExternal(url)
    return { action: 'deny' }
  })
  win.loadURL(origin)

  // 监听窗口关闭事件（不拦截刷新操作）
  win.on('closed', () => {
    win = null;
  })

  ipcMain.on('set-theme', (_, theme) => {
  if (win) {
    if (theme === 'dark') {
      win.setTitleBarOverlay({
        color: '#1E1E1E', // 暗色主题的颜色
        symbolColor: '#CCCCCC' // 暗色主题的符号颜色
      });
    } else {
      win.setTitleBarOverlay({
        color: 'white', // 亮色主题的颜色
        symbolColor: '#3D3D3D' // 亮色主题的符号颜色
      });
    }
  }
});
}


// 添加文件保存IPC处理程序
ipcMain.handle('save-file', async (_, { fileName, fileData }) => {
  try {
    // 文件大小限制 (50MB)
    const maxSize = 50 * 1024 * 1024;
    
    // 验证文件大小
    if (fileData.length > maxSize) {
      throw new Error('文件过大，最大支持50MB');
    }
    
    // 默认保存到用户文档目录下的FlowCalendar/resources文件夹
    const userDocumentsPath = app.getPath('documents');
    const filePath = path.join(userDocumentsPath, "FlowCalendar/resources", fileName);

    // 确保目录存在
    const dirPath = path.dirname(filePath);
    if (!fs.existsSync(dirPath)) {
      fs.mkdirSync(dirPath, { recursive: true });
    }

    // 保存文件
    fs.writeFileSync(filePath, Buffer.from(fileData));

    console.log('文件已保存:', filePath);
    return { success: true, filePath };
  } catch (error: any) {
    console.error('保存文件时出错:', error);
    return { success: false, error: error.message };
  }
});

// 添加选择保存路径的IPC处理程序
ipcMain.handle('save-file-dialog', async (_, { fileName }) => {
  const result = await dialog.showSaveDialog({
    defaultPath: fileName,
    filters: [
      { name: '所有文件', extensions: ['*'] }
    ]
  });
  
  return result;
});

// 添加打开文件的IPC处理程序
ipcMain.handle('open-file', async (_, filePath) => {
  try {
    // 验证文件是否存在
    if (!fs.existsSync(filePath)) {
      throw new Error('文件不存在');
    }
    
    // 使用系统默认应用打开文件
    await shell.openPath(filePath);
    
    return { success: true };
  } catch (error: any) {
    console.error('打开文件失败:', error);
    return { success: false, error: error.message };
  }
});



app.on('window-all-closed', () => {
  app.quit()
})

app.whenReady().then(async () => {
  origin = VITE_DEV_SERVER_URL ? new URL(VITE_DEV_SERVER_URL).origin : await startBackend()
  createWindow()
}).catch(error => {
  dialog.showErrorBox('FlowCalendar', error.message)
  app.quit()
})
