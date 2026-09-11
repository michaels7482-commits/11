package app.lomehakim.pilot;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.charset.StandardCharsets;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SecureStore {
    private static final String STORE_NAME = "support_circle_secure";
    private static final String VALUE_KEY = "encrypted_contacts";
    private static final String ANDROID_KEY_STORE = "AndroidKeyStore";

    // v1 is kept only for best-effort migration from development builds.
    private static final String LEGACY_KEY_ALIAS = "support_circle_aes_key_v1";
    private static final String KEY_ALIAS = "support_circle_aes_key_v2";
    private static final String VALUE_VERSION = "2";

    private final SharedPreferences preferences;

    SecureStore(Context context) {
        preferences = context.getSharedPreferences(STORE_NAME, Context.MODE_PRIVATE);
    }

    void save(String plaintext) throws Exception {
        SecretKey key = getOrCreateKey(KEY_ALIAS, false);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        // Always let Android generate a fresh random IV for ENCRYPT_MODE. The key's
        // caller-nonce authorization is relaxed only for compatibility with KeyMint
        // implementations that otherwise reject supplying the stored IV on DECRYPT_MODE.
        // We never provide our own IV while encrypting.
        cipher.init(Cipher.ENCRYPT_MODE, key);
        byte[] iv = cipher.getIV();
        if (iv == null || iv.length == 0) {
            throw new IllegalStateException("Android Keystore did not provide an IV");
        }
        byte[] encrypted = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));

        String value = VALUE_VERSION
                + "."
                + Base64.encodeToString(iv, Base64.NO_WRAP)
                + "."
                + Base64.encodeToString(encrypted, Base64.NO_WRAP);
        boolean ok = preferences.edit().putString(VALUE_KEY, value).commit();
        if (!ok) throw new IllegalStateException("Secure preferences commit failed");
    }

    String load() {
        String value = preferences.getString(VALUE_KEY, null);
        if (value == null || value.isEmpty()) return "[]";

        // Current format: 2.<iv>.<ciphertext>
        if (value.startsWith(VALUE_VERSION + ".")) {
            try {
                String[] parts = value.split("\\.", 3);
                if (parts.length != 3) return "[]";
                return decrypt(parts[1], parts[2], getOrCreateKey(KEY_ALIAS, false));
            } catch (Exception ignored) {
                return "[]";
            }
        }

        // Development-build migration: <iv>.<ciphertext>. If the platform can still
        // decrypt the old key, immediately rewrite it using the current format.
        try {
            String[] parts = value.split("\\.", 2);
            if (parts.length != 2) return "[]";
            String plain = decrypt(parts[0], parts[1], getOrCreateKey(LEGACY_KEY_ALIAS, true));
            try {
                save(plain);
            } catch (Exception ignored) {
                // The data was successfully recovered; do not hide it merely because
                // the migration rewrite failed. A later save can retry the migration.
            }
            return plain;
        } catch (Exception ignored) {
            return "[]";
        }
    }

    void clear() {
        preferences.edit().remove(VALUE_KEY).commit();
    }

    private String decrypt(String ivBase64, String encryptedBase64, SecretKey key) throws Exception {
        byte[] iv = Base64.decode(ivBase64, Base64.NO_WRAP);
        byte[] encrypted = Base64.decode(encryptedBase64, Base64.NO_WRAP);
        if (iv.length == 0 || encrypted.length == 0) throw new IllegalArgumentException("Empty encrypted value");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] plain = cipher.doFinal(encrypted);
        return new String(plain, StandardCharsets.UTF_8);
    }

    private SecretKey getOrCreateKey(String alias, boolean randomizedEncryptionRequired) throws Exception {
        KeyStore keyStore = KeyStore.getInstance(ANDROID_KEY_STORE);
        keyStore.load(null);
        if (keyStore.containsAlias(alias)) {
            KeyStore.SecretKeyEntry entry = (KeyStore.SecretKeyEntry) keyStore.getEntry(alias, null);
            return entry.getSecretKey();
        }

        KeyGenerator keyGenerator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEY_STORE);
        KeyGenParameterSpec spec = new KeyGenParameterSpec.Builder(
                alias,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setRandomizedEncryptionRequired(randomizedEncryptionRequired)
                .build();
        keyGenerator.init(spec);
        return keyGenerator.generateKey();
    }
}
