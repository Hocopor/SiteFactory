import { useEffect, useState } from 'react';
import { Alert, FlatList, Pressable, SafeAreaView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Link } from 'expo-router';
import { createProject, getProjects, hasAccessToken, login, logout } from '../lib/api';

export default function HomeScreen() {
  const [projects, setProjects] = useState<any[]>([]);
  const [title, setTitle] = useState('');
  const [slug, setSlug] = useState('');
  const [stylePreset, setStylePreset] = useState('premium feminine');
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [authed, setAuthed] = useState(hasAccessToken());

  async function load() {
    if (!hasAccessToken()) return;
    try {
      setProjects(await getProjects());
      setAuthed(true);
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось загрузить проекты');
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onLogin() {
    if (!username.trim() || !password.trim()) {
      Alert.alert('Нужно заполнить', 'Укажи username и password');
      return;
    }
    try {
      setLoading(true);
      await login(username.trim(), password);
      setAuthed(true);
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось войти');
    } finally {
      setLoading(false);
    }
  }

  async function onCreate() {
    if (!title.trim() || !slug.trim()) {
      Alert.alert('Нужно заполнить', 'Укажи название и slug');
      return;
    }
    try {
      setLoading(true);
      await createProject({ title, slug, provider_default: 'stub', style_preset: stylePreset });
      setTitle('');
      setSlug('');
      await load();
    } catch (e: any) {
      Alert.alert('Ошибка', e.message || 'Не удалось создать проект');
    } finally {
      setLoading(false);
    }
  }

  if (!authed) {
    return (
      <SafeAreaView style={styles.screen}>
        <View style={styles.card}>
          <Text style={styles.title}>Site Factory v5</Text>
          <Text style={styles.muted}>Войди под оператором, чтобы видеть проекты и запускать preview/prod pipeline.</Text>
          <TextInput value={username} onChangeText={setUsername} placeholder="Username" style={styles.input} autoCapitalize="none" />
          <TextInput value={password} onChangeText={setPassword} placeholder="Password" style={styles.input} secureTextEntry />
          <Pressable style={styles.button} onPress={onLogin} disabled={loading}>
            <Text style={styles.buttonText}>{loading ? 'Входим...' : 'Войти'}</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.screen}>
      <Text style={styles.title}>Site Factory v5</Text>
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Новый проект</Text>
        <TextInput value={title} onChangeText={setTitle} placeholder="Название" style={styles.input} />
        <TextInput value={slug} onChangeText={setSlug} placeholder="slug" style={styles.input} autoCapitalize="none" />
        <TextInput value={stylePreset} onChangeText={setStylePreset} placeholder="style preset" style={styles.input} />
        <Pressable style={styles.button} onPress={onCreate} disabled={loading}>
          <Text style={styles.buttonText}>{loading ? 'Создаём...' : 'Создать проект'}</Text>
        </Pressable>
        <Pressable style={styles.buttonSecondary} onPress={() => { logout(); setAuthed(false); setProjects([]); }}>
          <Text>Выйти</Text>
        </Pressable>
      </View>
      <FlatList
        data={projects}
        keyExtractor={(item) => String(item.id)}
        contentContainerStyle={{ gap: 12, paddingBottom: 32 }}
        renderItem={({ item }) => (
          <Link href={{ pathname: '/project/[id]', params: { id: String(item.id) } }} asChild>
            <Pressable style={styles.card}>
              <Text style={styles.projectTitle}>{item.title}</Text>
              <Text>{item.primary_domain || 'domain pending'}</Text>
              <Text style={styles.muted}>Preview: {item.preview_domain || '—'}</Text>
              <Text style={styles.muted}>Style: {item.style_preset || 'auto'}</Text>
            </Pressable>
          </Link>
        )}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f6f1ee', padding: 16, gap: 12 },
  title: { fontSize: 28, fontWeight: '700', marginTop: 8 },
  card: { backgroundColor: '#fff', padding: 16, borderRadius: 18, gap: 8 },
  cardTitle: { fontSize: 18, fontWeight: '600' },
  input: { backgroundColor: '#f4f4f5', borderRadius: 12, paddingHorizontal: 14, paddingVertical: 12 },
  button: { backgroundColor: '#111827', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonSecondary: { backgroundColor: '#e5e7eb', borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  buttonText: { color: '#fff', fontWeight: '700' },
  projectTitle: { fontSize: 18, fontWeight: '700' },
  muted: { color: '#6b7280' },
});
