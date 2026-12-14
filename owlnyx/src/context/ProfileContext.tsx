import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { prettyLabel } from '@/lib/format';
import { api, type ActionMapping, type Gesture, type Profile } from '@/services/api';

interface ProfileContextValue {
  profiles: Profile[];
  activeProfile: Profile | null;
  /** Gestures of the active profile. */
  gestures: Gesture[];
  /** Mappings of the active profile, by gesture id. */
  mappings: Record<string, ActionMapping>;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  refreshMappings: () => Promise<void>;
  activate: (profileId: string) => Promise<void>;
  gestureName: (label: string | null | undefined) => string;
}

const ProfileContext = createContext<ProfileContextValue | null>(null);

export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [mappingList, setMappingList] = useState<ActionMapping[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const activeProfile = profiles.find((profile) => profile.active) ?? null;
  const activeId = activeProfile?.id;

  const refresh = useCallback(async () => {
    try {
      setProfiles(await api.profiles());
      setError(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Profiles could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshMappings = useCallback(async () => {
    if (!activeId) return;
    try {
      setMappingList(await api.mappings(activeId));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Mappings could not be loaded.');
    }
  }, [activeId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    setMappingList([]);
    void refreshMappings();
  }, [refreshMappings]);

  const activate = useCallback(async (profileId: string) => {
    await api.activateProfile(profileId);
    await refresh();
  }, [refresh]);

  const gestures = useMemo(() => activeProfile?.gestures ?? [], [activeProfile]);
  const mappings = useMemo(
    () => Object.fromEntries(mappingList.map((mapping) => [mapping.gesture_id, mapping])),
    [mappingList],
  );
  const gestureName = useCallback(
    (label: string | null | undefined) => {
      if (!label) return '';
      return gestures.find((gesture) => gesture.id === label)?.name ?? prettyLabel(label);
    },
    [gestures],
  );

  const value = useMemo(
    () => ({ profiles, activeProfile, gestures, mappings, loading, error, refresh, refreshMappings, activate, gestureName }),
    [profiles, activeProfile, gestures, mappings, loading, error, refresh, refreshMappings, activate, gestureName],
  );
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
}

export function useProfiles(): ProfileContextValue {
  const context = useContext(ProfileContext);
  if (context === null) throw new Error('useProfiles must be used within ProfileProvider.');
  return context;
}
