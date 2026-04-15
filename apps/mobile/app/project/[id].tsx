import * as DocumentPicker from 'expo-document-picker';
import * as Linking from 'expo-linking';
import { useEffect, useMemo, useState } from 'react';
import { Alert, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useLocalSearchParams } from 'expo-router';
import { approveRun, createRun, getAssets, getAssetSlots, getMessages, getProjectOverview, getProjectSummary, getRunEvents, getRuns, retryRun, rollbackProject, uploadAsset } from '../../lib/api';

export default function ProjectScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [overview, setOverview] = useState<any | null>(null);
  const [summary, setSummary] = useState<any | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [assets, setAssets] = useState<any[]>([]);
  const [slots, setSlots] = useState<string[]>([]);
  const [prompt, setPrompt] = useState('');
  const [slotName, setSlotName] = useState('hero.primary');
  const [assetDescription, setAssetDescription] = useState('');
  const [busy, setBusy] = useState(false);

  async function load() {
    if (!id) return;
    const [overviewData, summaryData, messagesData, runsData, assetsData, slotData] = await Promise.all([
      getProjectOverview(id),
      getProjectSummary(id),
      getMessages(id),
      getRuns(id),
      getAssets(id),
      getAssetSlots(id),
    ]);
    setOverview(overviewData);
    setSummary(summaryData);
    setMessages(messagesData);
    setRuns(runsData);
    setAssets(assetsData);
    setSlots(slotData.slots || []);
    const latestRunId = overviewData?.latest_run?.id;
    if (latestRunId) {
      setEvents(await getRunEvents(latestRunId));
    } else {
      setEvents([]);
    }
  }

  useEffect(() => {
    load().catch((e) => Alert.alert('Ошибка', e.message || 'Не удалось загрузить проект'));
    const timer = setInterval(() => load().catch(() => {}), 4500);
    return () => clearInterval(timer);
  }, [id]);

  const project = overview?.project;
  const latestRun = overview?.latest_run;
  const pendingApproval = useMemo(() => runs.find((run) => run.status === 'READY_FOR_APPROVAL'), [runs]);
  const retryableRun = useMemo(() => runs.find((run) => run.status === 'FAILED_NEEDS_OPERATOR'), [runs]);

  async function onSendPrompt() {
    if (!id || !prompt.trim()) return;
    try {
      setBusy(true);
      await createRun(id, { prompt, channel: 'mobile', provider: project?.provider_default || 'stub' });
      setPrompt('');
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось отправить задачу');
    } finally {
      setBusy(false);
    }
  }

  async function onUpload() {
    if (!id) return;
    const result = await DocumentPicker.getDocumentAsync({ multiple: false, copyToCacheDirectory: true });
    if (result.canceled || !result.assets?.[0]) return;
    const asset = result.assets[0];
    try {
      setBusy(true);
      await uploadAsset(id, { uri: asset.uri, name: asset.name, mimeType: asset.mimeType || undefined, slotName, description: assetDescription });
      setAssetDescription('');
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось загрузить файл');
    } finally {
      setBusy(false);
    }
  }

  async function onApprove() {
    if (!pendingApproval) return;
    try {
      setBusy(true);
      await approveRun(pendingApproval.id);
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось утвердить preview');
    } finally {
      setBusy(false);
    }
  }

  async function onRetry() {
    if (!retryableRun) return;
    try {
      setBusy(true);
      await retryRun(retryableRun.id);
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось перезапустить run');
    } finally {
      setBusy(false);
    }
  }

  async function onRollback() {
    if (!id) return;
    try {
      setBusy(true);
      await rollbackProject(id);
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось выполнить rollback');
    } finally {
      setBusy(false);
    }
  }

  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.title}>{project?.title || 'Проект'}</Text>
        <View style={styles.card}>
          <Text>Production: {project?.primary_domain || '—'}</Text>
          <Text>Preview: {project?.preview_domain || '—'}</Text>
          <Text style={styles.small}>Текущий статус: {latestRun?.status || 'нет активных run-ов'}</Text>
          <Text style={styles.small}>Style preset: {summary?.style_preset || project?.style_preset || 'auto'}</Text>
          {project?.repo_url ? <Pressable onPress={() => Linking.openURL(project.repo_url)}><Text style={styles.link}>GitHub repo</Text></Pressable> : null}
          {project?.current_preview_url ? <Pressable onPress={() => Linking.openURL(project.current_preview_url)}><Text style={styles.link}>Открыть текущий preview</Text></Pressable> : null}
          {project?.current_production_url ? <Pressable onPress={() => Linking.openURL(project.current_production_url)}><Text style={styles.link}>Открыть текущий production</Text></Pressable> : null}
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Новая задача</Text>
          <TextInput value={prompt} onChangeText={setPrompt} placeholder="Напиши, что изменить или создать" multiline style={[styles.input, { minHeight: 110, textAlignVertical: 'top' }]} />
          <Pressable style={styles.button} onPress={onSendPrompt} disabled={busy}>
            <Text style={styles.buttonText}>{busy ? 'Работаем...' : 'Запустить run'}</Text>
          </Pressable>
          {pendingApproval ? <Pressable style={styles.buttonApprove} onPress={onApprove} disabled={busy}><Text style={styles.buttonText}>Утвердить preview</Text></Pressable> : null}
          {retryableRun ? <Pressable style={styles.buttonWarning} onPress={onRetry} disabled={busy}><Text style={styles.buttonText}>Перезапустить run</Text></Pressable> : null}
          <Pressable style={styles.buttonSecondary} onPress={onRollback} disabled={busy}><Text>Rollback production</Text></Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Загрузка медиа</Text>
          <TextInput value={slotName} onChangeText={setSlotName} placeholder="slot name" style={styles.input} />
          <TextInput value={assetDescription} onChangeText={setAssetDescription} placeholder="описание медиа" style={styles.input} />
          <View style={styles.slotWrap}>{slots.map((slot) => <Pressable key={slot} style={styles.slotChip} onPress={() => setSlotName(slot)}><Text>{slot}</Text></Pressable>)}</View>
          <Pressable style={styles.buttonSecondary} onPress={onUpload} disabled={busy}><Text>Загрузить файл</Text></Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Качество проекта</Text>
          <Text>Images: {summary?.asset_counts?.images || 0} · Videos: {summary?.asset_counts?.videos || 0} · Voices: {summary?.asset_counts?.voices || 0}</Text>
          <Text style={styles.small}>Слоты hero/gallery помогают системе точнее встраивать фото и видео в блоки сайта.</Text>
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>События последнего run-а</Text>
          {events.length ? events.slice().reverse().map((event) => (
            <View key={event.id} style={styles.item}>
              <Text style={styles.itemTitle}>{event.status} · {event.event_type}</Text>
              <Text>{event.message || '—'}</Text>
            </View>
          )) : <Text style={styles.small}>Событий пока нет</Text>}
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Ассеты</Text>
          {assets.map((asset) => (
            <View key={asset.id} style={styles.item}>
              <Text style={styles.itemTitle}>#{asset.id} — {asset.type} · {asset.slot_name || 'auto'}</Text>
              <Text>{asset.description || asset.transcript_text || asset.original_filename || '—'}</Text>
            </View>
          ))}
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Run-ы</Text>
          {runs.map((run) => (
            <View key={run.id} style={styles.item}>
              <Text style={styles.itemTitle}>#{run.id} — {run.status}</Text>
              <Text>{run.prompt}</Text>
              {run.result_summary ? <Text style={styles.small}>{run.result_summary}</Text> : null}
              {run.preview_url ? <Text style={styles.small}>Preview: {run.preview_url}</Text> : null}
              {run.production_url ? <Text style={styles.small}>Production: {run.production_url}</Text> : null}
            </View>
          ))}
        </View>

        <View style={styles.card}>
          <Text style={styles.cardTitle}>Сообщения</Text>
          {messages.map((message) => (
            <View key={message.id} style={styles.item}>
              <Text style={styles.itemTitle}>{message.role || 'user'} — {message.channel}</Text>
              <Text>{message.text}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f6f1ee' },
  content: { padding: 16, gap: 12, paddingBottom: 40 },
  title: { fontSize: 28, fontWeight: '700' },
  card: { backgroundColor: '#fff', padding: 16, borderRadius: 18, gap: 8 },
  cardTitle: { fontSize: 18, fontWeight: '700' },
  input: { backgroundColor: '#f4f4f5', borderRadius: 12, paddingHorizontal: 14, paddingVertical: 12 },
  row: { flexDirection: 'row', gap: 10 },
  button: { flex: 1, backgroundColor: '#111827', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonSecondary: { flex: 1, backgroundColor: '#e5e7eb', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonApprove: { backgroundColor: '#047857', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonWarning: { backgroundColor: '#b45309', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonText: { color: '#fff', fontWeight: '700' },
  item: { padding: 12, borderRadius: 12, backgroundColor: '#fafafa', gap: 4 },
  itemTitle: { fontWeight: '700' },
  link: { color: '#2563eb', fontWeight: '600' },
  small: { color: '#6b7280', fontSize: 12 },
  slotWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  slotChip: { backgroundColor: '#f3f4f6', borderRadius: 999, paddingHorizontal: 12, paddingVertical: 8 },
});
