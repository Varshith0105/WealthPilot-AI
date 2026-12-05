import React, { useEffect, useState } from "react";
import { CheckCircle2, AlertCircle, Save, User } from "lucide-react";
import { getInitials, useProfile } from "../context/ProfileContext";

export const ProfileSettingsPage: React.FC = () => {
  const { profile, loading, error: loadError, updateProfile } = useProfile();
  const [fullName, setFullName] = useState(profile.display_name);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    setFullName(profile.display_name);
  }, [profile.display_name]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSuccessMsg(null);

    const trimmed = fullName.trim();
    if (!trimmed) {
      setFormError("Full Name cannot be empty. Please enter a valid display name.");
      return;
    }

    setSaving(true);
    try {
      const updated = await updateProfile(trimmed);
      setFullName(updated.display_name);
      setSuccessMsg(`Profile updated. Display name is now "${updated.display_name}".`);
    } catch (err: any) {
      setFormError(err?.message || "Failed to save profile changes.");
    } finally {
      setSaving(false);
    }
  };

  const previewInitials = getInitials(fullName.trim() || profile.display_name);

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h2 className="text-2xl font-bold text-[#030403]">Profile Settings</h2>
        <p className="text-sm text-[#575B53]">
          Manage your global WealthPilot AI display name and identity across all views
        </p>
      </div>

      {loadError && (
        <div className="wp-card p-4 border-red-200 bg-red-50 flex items-center gap-2 text-xs text-red-700">
          <AlertCircle size={15} />
          <span>{loadError}</span>
        </div>
      )}

      <div className="wp-card p-6 space-y-6">
        <div className="flex items-center gap-4 pb-5 border-b border-[#E7EAE6]">
          <div className="h-14 w-14 rounded-full bg-[#030403] text-white flex items-center justify-center text-lg font-bold tracking-wide shadow-sm">
            {previewInitials}
          </div>
          <div>
            <p className="text-base font-bold text-[#030403]">
              {fullName.trim() || profile.display_name}
            </p>
            <p className="text-xs text-[#575B53]">{profile.role_title}</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="profile-full-name"
              className="block text-xs font-semibold text-[#030403] mb-1.5"
            >
              Full Name
            </label>
            <div className="relative">
              <User
                size={15}
                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#575B53]"
              />
              <input
                id="profile-full-name"
                type="text"
                value={fullName}
                onChange={(e) => {
                  setFullName(e.target.value);
                  if (formError) setFormError(null);
                  if (successMsg) setSuccessMsg(null);
                }}
                disabled={loading || saving}
                placeholder="Enter your full name"
                maxLength={120}
                className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm text-[#030403] focus:outline-none focus:border-[#030403] transition"
              />
            </div>
            <p className="mt-1.5 text-[11px] text-[#575B53]">
              Saved globally to the backend database and reflected immediately in greetings, top bar, sidebar, and avatar initials.
            </p>
          </div>

          {formError && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-red-50 border border-red-200 flex items-center gap-2 text-xs font-medium text-red-700"
            >
              <AlertCircle size={15} className="shrink-0" />
              <span>{formError}</span>
            </div>
          )}

          {successMsg && (
            <div
              role="status"
              className="p-3 rounded-xl bg-[#5BD62A]/15 border border-[#5BD62A]/40 flex items-center gap-2 text-xs font-semibold text-[#1E6B07]"
            >
              <CheckCircle2 size={15} className="shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          <div className="pt-2 flex items-center gap-3">
            <button
              type="submit"
              disabled={saving || loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#030403] text-white text-sm font-semibold hover:bg-[#1a1c1a] disabled:opacity-50 transition shadow-sm"
            >
              <Save size={15} className="text-[#5BD62A]" />
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
