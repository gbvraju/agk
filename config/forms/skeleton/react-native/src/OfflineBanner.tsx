import { StyleSheet, Text, View } from "react-native";

type Props = { offline: boolean };

export function OfflineBanner({ offline }: Props) {
  if (!offline) {
    return null;
  }
  return (
    <View accessible accessibilityRole="alert" style={styles.banner}>
      <Text style={styles.text}>You are offline. What you change is kept on this phone.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  banner: { backgroundColor: "#5c3b00", padding: 8 },
  text: { color: "#ffffff" },
});
