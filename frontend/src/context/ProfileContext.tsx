import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { UserProfile } from "../types/api";

interface ProfileContextValue {
  profile: UserProfile;
  loading: boolean;
  error: string | null;
  refreshProfile: () => Promise<void>;
  updateProfile: (displayName: string, roleTitle?: string) => Promise<UserProfile>;
}

const DEFAULT_PROFILE: UserProfile = {
  user_key: "default",
  display_name: "Admin",
  role_title: "Portfolio Ops",
  initials: "A",
  updated_at: "",
};

const ProfileContext = createContext<ProfileContextValue | undefined>(undefined);

export function getInitials(name: string): string {
  const parts = name
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "A";
  if (parts.length === 1) return parts[0][0].toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export const ProfileProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [profile, setProfile] = useState<UserProfile>(DEFAULT_PROFILE);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshProfile = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getProfile();
      setProfile(data);
    } catch (err: any) {
      setError(err?.message || "Failed to load user profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const updateProfile = useCallback(async (displayName: string, roleTitle?: string) => {
    const trimmed = displayName.trim();
    if (!trimmed) {
      throw new Error("Full Name cannot be empty.");
    }
    const updated = await api.updateProfile({
      display_name: trimmed,
      ...(roleTitle !== undefined ? { role_title: roleTitle.trim() } : {}),
    });
    setProfile(updated);
    setError(null);
    return updated;
  }, []);

  return (
    <ProfileContext.Provider
      value={{ profile, loading, error, refreshProfile, updateProfile }}
    >
      {children}
    </ProfileContext.Provider>
  );
};

export function useProfile(): ProfileContextValue {
  const ctx = useContext(ProfileContext);
  if (!ctx) {
    throw new Error("useProfile must be used within a ProfileProvider");
  }
  return ctx;
}
