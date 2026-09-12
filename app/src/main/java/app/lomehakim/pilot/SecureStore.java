package app.lomehakim.pilot;

import android.annotation.SuppressLint;
import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.util.Log;

import java.nio.charset.StandardCharsets;
import java.security.KeyStore;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SecureStore {
    private static final String TAG = "LoMehakimStore";
    private static final String STORE_NAME = "support_circle_secure";
    private static final String VALUE_KEY = "encrypted_contacts";
    private static final String ANDROID_KEY_STORE = "AndroidKeyStore";

    // v1/v2 are kept only for best-effort migration from development builds.
    private static final String V1_KEY_ALIAS = "support_circle_aes_key_v1";
    private static final String V2_KEY_ALIAS = "support_circle_aes_key_v2";
    private static final String KEY_ALIAS = "support_circle_aes_key_v3";
    private static final String VALUE_VERSION = "3";

    private final SharedPreferences preferences;
    private boolean lastLoadFailed;

    SecureStore(Context context) {
        preferences = context.getSharedPreferences(STORE_NAME, Context.MODE_PRIVATE);
    }

    void save(String plaintext) throws Exception {
        // Fail closed after any unreadable encrypted payload. A normal save must never
        // silently replace ciphertext that we could not decrypt. Only an explicit clear()
        // action may reset this state.
        if (lastLoadFailed) {
            throw new IllegalStateException("Refusing to overwrite unreadable secure store; explicit clear required");
        }

        SecretKey key = getOrCreateKey(KEY_ALIAS, true);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        // Android/KeyMint generates the IV. We never supply a caller-controlled IV for
        // encryption and persist only IV + ciphertext in private SharedPreferences.
        cipher.init(Cipher.ENCRYPT_MODE, key);
        byte[] iv = cipher.getIV();
        if (iv == null || iv.length < 12) {
            throw new IllegalStateException("Android Keystore did not provide a valid GCM IV");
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
        lastLoadFailed = false;
        String value = preferences.getString(VALUE_KEY, null);
        if (value == null || value.isEmpty()) return "[]";

        // Current format: 3.<iv>.<ciphertext>
        if (value.startsWith(VALUE_VERSION + ".")) {
            try {
                String[] parts = value.split("\\.", 3);
                if (parts.length != 3) throw new IllegalArgumentException("Malformed v3 encrypted value");
                return decrypt(parts[1], parts[2], getOrCreateKey(KEY_ALIAS, true));
            } catch (Exception e) {
                lastLoadFailed = true;
                Log.e(TAG, "Unable to decrypt current secure store", e);
                return "[]";
            }
        }

        // Development-build migration from v2: 2.<iv>.<ciphertext>.
        if (value.startsWith("2.")) {
            try {
                String[] parts = value.split("\\.", 3);
                if (parts.length != 3) throw new IllegalArgumentException("Malformed v2 encrypted value");
                String plain = decrypt(parts[1], parts[2], getOrCreateKey(V2_KEY_ALIAS, false));
                try { save(plain); } catch (Exception rewriteError) {
                    Log.w(TAG, "Recovered v2 store but v3 migration write failed", rewriteError);
                }
                return plain;
            } catch (Exception e) {
                lastLoadFailed = true;
                Log.e(TAG, "Unable to decrypt v2 secure store", e);
                return "[]";
            }
        }

        // Development-build migration from v1: <iv>.<ciphertext>.
        try {
            String[] parts = value.split("\\.", 2);
            if (parts.length != 2) throw new IllegalArgumentException("Malformed legacy encrypted value");
            String plain = decrypt(parts[0], parts[1], getOrCreateKey(V1_KEY_ALIAS, true));
            try { save(plain); } catch (Exception rewriteError) {
                Log.w(TAG, "Recovered v1 store but v3 migration write failed", rewriteError);
            }
            return plain;
        } catch (Exception e) {
            lastLoadFailed = true;
            Log.e(TAG, "Unable to decrypt legacy secure store", e);
            return "[]";
        }
    }

    boolean lastLoadFailed() {
        return lastLoadFailed;
    }

    @SuppressLint("ApplySharedPref")
    boolean clear() {
        // Deliberately synchronous: after the user explicitly clears the private circle,
        // this method must not return success while stale ciphertext remains on disk.
        boolean ok = preferences.edit().remove(VALUE_KEY).commit();
        if (!ok) {
            Log.w(TAG, "Secure store clear commit failed");
            return false;
        }
        lastLoadFailed = false;
        return true;
    }

    private String decrypt(String ivBase64, String encryptedBase64, SecretKey key) throws Exception {
        byte[] iv = Base64.decode(ivBase64, Base64.NO_WRAP);
        byte[] encrypted = Base64.decode(encryptedBase64, Base64.NO_WRAP);
        if (iv.length < 12 || encrypted.length == 0) throw new IllegalArgumentException("Invalid encrypted value");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] plain = cipher.doFinal(encrypted);
        return new String(plain, StandardCharsets.UTF_8);
    }

    private SecretKey getOrCreateKey(String alias, boolean randomizedEncryptionRequired) throws Exception {
        KeyStore keyStore = KeyStore.getInstance(ANDROID_KEY_STORE);
        keyStore.load(null);
        if (keyStore.containsAlias(alias)) {
            KeyStore.Entry existing = keyStore.getEntry(alias, null);
            if (!(existing instanceof KeyStore.SecretKeyEntry)) {
                throw new IllegalStateException("Keystore alias is not a secret key");
            }
            return ((KeyStore.SecretKeyEntry) existing).getSecretKey();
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
