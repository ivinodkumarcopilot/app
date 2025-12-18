import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import * as WebBrowser from 'expo-web-browser';
import * as Linking from 'expo-linking';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import api, { API_URL } from '../utils/api';
import { User } from '../types';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: () => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    checkExistingSession();
    
    // Handle deep links for auth callback
    const subscription = Linking.addEventListener('url', handleDeepLink);
    
    // Check for initial URL (cold start)
    Linking.getInitialURL().then(url => {
      if (url) {
        handleUrl(url);
      }
    });
    
    return () => {
      subscription.remove();
    };
  }, []);

  const checkExistingSession = async () => {
    try {
      const token = await SecureStore.getItemAsync('session_token');
      if (token) {
        await fetchCurrentUser();
      }
    } catch (error) {
      console.log('Error checking session:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDeepLink = (event: { url: string }) => {
    handleUrl(event.url);
  };

  const handleUrl = async (url: string) => {
    try {
      // Parse session_id from URL (supports both # and ? formats)
      const sessionIdMatch = url.match(/[?#]session_id=([^&]+)/);
      if (sessionIdMatch) {
        const sessionId = sessionIdMatch[1];
        await exchangeSessionId(sessionId);
      }
    } catch (error) {
      console.error('Error handling deep link:', error);
    }
  };

  const exchangeSessionId = async (sessionId: string) => {
    try {
      const response = await api.post('/auth/session', null, {
        params: { session_id: sessionId }
      });
      
      const { session_token } = response.data;
      await SecureStore.setItemAsync('session_token', session_token);
      await fetchCurrentUser();
    } catch (error) {
      console.error('Error exchanging session:', error);
      throw error;
    }
  };

  const fetchCurrentUser = async () => {
    try {
      const response = await api.get('/auth/me');
      setUser(response.data);
    } catch (error) {
      console.log('Error fetching user:', error);
      await SecureStore.deleteItemAsync('session_token');
      setUser(null);
    }
  };

  const login = async () => {
    try {
      const redirectUrl = Platform.OS === 'web'
        ? `${API_URL}/`
        : Linking.createURL('/');
      
      const authUrl = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
      
      if (Platform.OS === 'web') {
        window.location.href = authUrl;
      } else {
        const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUrl);
        
        if (result.type === 'success' && result.url) {
          await handleUrl(result.url);
        }
      }
    } catch (error) {
      console.error('Login error:', error);
      throw error;
    }
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch (error) {
      console.log('Logout error:', error);
    } finally {
      await SecureStore.deleteItemAsync('session_token');
      setUser(null);
    }
  };

  const refreshUser = async () => {
    await fetchCurrentUser();
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
