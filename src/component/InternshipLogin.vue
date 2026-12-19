<template>
  <div class="login-card" aria-live="polite">
    <strong>登录小红书</strong>
    <p>{{ status }}</p>
    <img v-if="qr" :src="qr" alt="用小红书 App 扫码登录" width="168" height="168" />
    <button v-if="ready" @click="$emit('retry')">继续本次检索</button>
    <button v-else-if="stopped" @click="begin">重新获取二维码</button>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue';
import { backend } from '../service/backend';

defineEmits<{ retry: [] }>();
const qr = ref('');
const status = ref('');
const ready = ref(false);
const stopped = ref(false);
const controller = new AbortController();
let timer: number;
let deadline = 0;

async function request(initial: boolean) {
  try {
    const response = await fetch(backend + '/api/internships/login' + (initial ? '' : '/status'), {
      method: 'POST', cache: 'no-store', signal: controller.signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || '登录失败，请稍后重试。');
    if (data.logged_in) {
      qr.value = '';
      ready.value = true;
      status.value = '已登录，可以继续检索了。';
      return;
    }
    if (initial) {
      if (!data.qr?.startsWith('data:image/png;base64,')) throw new Error('二维码不可用。');
      qr.value = data.qr;
      status.value = '请用小红书 App 扫码，在手机上确认登录。';
      deadline = Date.now() + 120000;
    }
    if (Date.now() >= deadline) throw new Error('二维码已过期。');
    timer = window.setTimeout(() => request(false), 3000);
  } catch (e) {
    qr.value = '';
    status.value = e instanceof Error ? e.message : '登录失败，请稍后重试。';
    stopped.value = true;
  }
}

function begin() {
  stopped.value = false;
  status.value = '正在获取登录二维码…';
  request(true);
}
onMounted(begin);
onUnmounted(() => {
  controller.abort();
  window.clearTimeout(timer);
});
</script>

<style scoped>
.login-card { font-size: 13px; line-height: 1.6; }
.login-card img { display: block; padding: 8px; background: white; border-radius: 8px; }
.login-card button { color: white; background: #20755f; padding: 8px 14px; border-radius: 7px; border: 0; cursor: pointer; }
</style>
