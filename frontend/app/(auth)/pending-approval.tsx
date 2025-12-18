import React from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  SafeAreaView,
} from 'react-native';
import { useAuth } from '../../contexts/AuthContext';
import { Ionicons } from '@expo/vector-icons';
import { ApprovalStatus } from '../../types';

export default function PendingApprovalScreen() {
  const { user, logout } = useAuth();

  const isRejected = user?.approval_status === ApprovalStatus.REJECTED;

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.content}>
        <View style={styles.iconContainer}>
          {isRejected ? (
            <Ionicons name="close-circle" size={100} color="#ef4444" />
          ) : (
            <Ionicons name="time" size={100} color="#f59e0b" />
          )}
        </View>

        <Text style={styles.title}>
          {isRejected ? 'Application Rejected' : 'Pending Approval'}
        </Text>

        <Text style={styles.message}>
          {isRejected
            ? 'Unfortunately, your application to join the community has been rejected. Please contact an admin for more information.'
            : `Your profile is awaiting approval from community members. You have received ${user?.approval_count || 0}/5 approvals so far.`}
        </Text>

        {!isRejected && (
          <View style={styles.progressContainer}>
            <View style={styles.progressBar}>
              <View
                style={[
                  styles.progressFill,
                  { width: `${((user?.approval_count || 0) / 5) * 100}%` },
                ]}
              />
            </View>
            <Text style={styles.progressText}>
              {user?.approval_count || 0} of 5 approvals received
            </Text>
          </View>
        )}

        <View style={styles.infoBox}>
          <Ionicons name="information-circle" size={24} color="#6366f1" />
          <Text style={styles.infoText}>
            {isRejected
              ? 'You can log out and try again later.'
              : "You'll receive a notification once you're approved. This typically takes 1-2 days."}
          </Text>
        </View>

        <TouchableOpacity style={styles.logoutButton} onPress={logout}>
          <Text style={styles.logoutButtonText}>Log Out</Text>
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  content: {
    flex: 1,
    padding: 24,
    justifyContent: 'center',
    alignItems: 'center',
  },
  iconContainer: {
    marginBottom: 24,
  },
  title: {
    fontSize: 28,
    fontWeight: '700',
    color: '#1f2937',
    textAlign: 'center',
    marginBottom: 16,
  },
  message: {
    fontSize: 16,
    color: '#6b7280',
    textAlign: 'center',
    lineHeight: 24,
    paddingHorizontal: 16,
    marginBottom: 32,
  },
  progressContainer: {
    width: '100%',
    marginBottom: 32,
  },
  progressBar: {
    height: 12,
    backgroundColor: '#e5e7eb',
    borderRadius: 6,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: '#6366f1',
    borderRadius: 6,
  },
  progressText: {
    fontSize: 14,
    color: '#6b7280',
    textAlign: 'center',
    marginTop: 8,
  },
  infoBox: {
    flexDirection: 'row',
    backgroundColor: '#eff6ff',
    padding: 16,
    borderRadius: 12,
    marginBottom: 32,
    alignItems: 'flex-start',
  },
  infoText: {
    flex: 1,
    fontSize: 14,
    color: '#3b82f6',
    marginLeft: 12,
    lineHeight: 20,
  },
  logoutButton: {
    backgroundColor: '#ef4444',
    paddingVertical: 14,
    paddingHorizontal: 32,
    borderRadius: 12,
  },
  logoutButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});
