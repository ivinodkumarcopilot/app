import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  SafeAreaView,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
  RefreshControl,
} from 'react-native';
import { useAuth } from '../../contexts/AuthContext';
import { Ionicons } from '@expo/vector-icons';
import api from '../../utils/api';
import { ApprovalRequest, ApprovalStatus } from '../../types';

export default function ApprovalsScreen() {
  const { user } = useAuth();
  const [requests, setRequests] = useState<ApprovalRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [processingId, setProcessingId] = useState<string | null>(null);

  useEffect(() => {
    fetchApprovalRequests();
  }, []);

  const fetchApprovalRequests = async () => {
    try {
      const response = await api.get('/approvals/pending');
      setRequests(response.data);
    } catch (error) {
      console.error('Error fetching approvals:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const handleApproval = async (requestId: string, approved: boolean) => {
    const action = approved ? 'approve' : 'reject';
    
    Alert.alert(
      `${approved ? 'Approve' : 'Reject'} Member`,
      `Are you sure you want to ${action} this member request?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: approved ? 'Approve' : 'Reject',
          style: approved ? 'default' : 'destructive',
          onPress: async () => {
            try {
              setProcessingId(requestId);
              await api.post(`/approvals/${requestId}`, { approved });
              
              // Remove from list
              setRequests(requests.filter(r => r.request_id !== requestId));
              
              Alert.alert(
                'Success',
                `Member request ${approved ? 'approved' : 'rejected'} successfully`
              );
            } catch (error: any) {
              console.error('Error processing approval:', error);
              Alert.alert(
                'Error',
                error.response?.data?.detail || `Failed to ${action} request`
              );
            } finally {
              setProcessingId(null);
            }
          },
        },
      ]
    );
  };

  const onRefresh = () => {
    setRefreshing(true);
    fetchApprovalRequests();
  };

  const renderApprovalRequest = ({ item }: { item: ApprovalRequest }) => (
    <View style={styles.requestCard}>
      <View style={styles.requestHeader}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>
            {item.requester_name.charAt(0).toUpperCase()}
          </Text>
        </View>
        <View style={styles.requestInfo}>
          <Text style={styles.requesterName}>{item.requester_name}</Text>
          <Text style={styles.requesterEmail}>{item.requester_email}</Text>
          <View style={styles.requesterDetails}>
            <View style={styles.detailBadge}>
              <Ionicons name="calendar" size={14} color="#6b7280" />
              <Text style={styles.detailText}>{item.requester_age} years</Text>
            </View>
            <View style={styles.detailBadge}>
              <Ionicons 
                name={item.requester_gender === 'male' ? 'male' : item.requester_gender === 'female' ? 'female' : 'male-female'} 
                size={14} 
                color="#6b7280" 
              />
              <Text style={styles.detailText}>
                {item.requester_gender.charAt(0).toUpperCase() + item.requester_gender.slice(1)}
              </Text>
            </View>
          </View>
        </View>
      </View>

      <View style={styles.actionButtons}>
        <TouchableOpacity
          style={[styles.actionButton, styles.rejectButton]}
          onPress={() => handleApproval(item.request_id, false)}
          disabled={processingId === item.request_id}
        >
          {processingId === item.request_id ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <>
              <Ionicons name="close-circle" size={20} color="#fff" />
              <Text style={styles.actionButtonText}>Reject</Text>
            </>
          )}
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.actionButton, styles.approveButton]}
          onPress={() => handleApproval(item.request_id, true)}
          disabled={processingId === item.request_id}
        >
          {processingId === item.request_id ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <>
              <Ionicons name="checkmark-circle" size={20} color="#fff" />
              <Text style={styles.actionButtonText}>Approve</Text>
            </>
          )}
        </TouchableOpacity>
      </View>
    </View>
  );

  if (loading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#6366f1" />
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      {requests.length === 0 ? (
        <View style={styles.emptyContainer}>
          <Ionicons name="checkmark-done-circle" size={80} color="#d1d5db" />
          <Text style={styles.emptyTitle}>No Pending Approvals</Text>
          <Text style={styles.emptyText}>
            You don't have any pending approval requests at the moment
          </Text>
        </View>
      ) : (
        <FlatList
          data={requests}
          renderItem={renderApprovalRequest}
          keyExtractor={(item) => item.request_id}
          contentContainerStyle={styles.listContent}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={onRefresh} />
          }
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  emptyContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 32,
  },
  emptyTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: '#1f2937',
    marginTop: 16,
    marginBottom: 8,
  },
  emptyText: {
    fontSize: 16,
    color: '#6b7280',
    textAlign: 'center',
    lineHeight: 24,
  },
  listContent: {
    padding: 16,
  },
  requestCard: {
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
  },
  requestHeader: {
    flexDirection: 'row',
    marginBottom: 16,
  },
  avatar: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: '#eff6ff',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  avatarText: {
    fontSize: 24,
    fontWeight: '700',
    color: '#6366f1',
  },
  requestInfo: {
    flex: 1,
  },
  requesterName: {
    fontSize: 18,
    fontWeight: '600',
    color: '#1f2937',
    marginBottom: 4,
  },
  requesterEmail: {
    fontSize: 14,
    color: '#6b7280',
    marginBottom: 8,
  },
  requesterDetails: {
    flexDirection: 'row',
    gap: 12,
  },
  detailBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#f3f4f6',
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 6,
    gap: 4,
  },
  detailText: {
    fontSize: 12,
    color: '#6b7280',
    fontWeight: '500',
  },
  actionButtons: {
    flexDirection: 'row',
    gap: 12,
  },
  actionButton: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 12,
    borderRadius: 8,
    gap: 8,
  },
  approveButton: {
    backgroundColor: '#10b981',
  },
  rejectButton: {
    backgroundColor: '#ef4444',
  },
  actionButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});
