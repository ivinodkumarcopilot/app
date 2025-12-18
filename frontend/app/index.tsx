import React, { useEffect } from 'react';
import { View, ActivityIndicator, StyleSheet } from 'react-native';
import { useRouter, useSegments } from 'expo-router';
import { useAuth } from '../contexts/AuthContext';
import { ApprovalStatus } from '../types';

export default function Index() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const segments = useSegments();

  useEffect(() => {
    if (loading) return;

    const inAuthGroup = segments[0] === '(auth)';
    const inTabsGroup = segments[0] === '(tabs)';

    if (!user) {
      // Not logged in
      if (!inAuthGroup) {
        router.replace('/(auth)/login');
      }
    } else {
      // Logged in
      if (!user.age || !user.gender) {
        // Need to complete registration
        if (segments[0] !== '(auth)' || segments[1] !== 'register') {
          router.replace('/(auth)/register');
        }
      } else if (user.approval_status === ApprovalStatus.PENDING || user.approval_status === ApprovalStatus.REJECTED) {
        // Waiting for approval or rejected
        if (segments[0] !== '(auth)' || segments[1] !== 'pending-approval') {
          router.replace('/(auth)/pending-approval');
        }
      } else if (user.approval_status === ApprovalStatus.APPROVED) {
        // Approved - go to main app
        if (!inTabsGroup) {
          router.replace('/(tabs)/home');
        }
      }
    }
  }, [user, loading, segments]);

  return (
    <View style={styles.container}>
      <ActivityIndicator size="large" color="#6366f1" />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f8f9fa',
  },
});
