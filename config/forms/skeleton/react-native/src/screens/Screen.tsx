import { StyleSheet, Text, View } from "react-native";

import { OfflineBanner } from "../OfflineBanner";

export const STATES = [{{states}}] as const;
export type State = (typeof STATES)[number];

const TEXT: Record<State, string> = {
{{texts}}
};

type Props = { state?: State };

export function {{name}}({ state = "{{first}}" }: Props) {
  return (
    <View style={styles.screen}>
      <OfflineBanner offline={state === "offline"} />
      <Text accessibilityRole="header">{{title}}</Text>
      <Text>{TEXT[state]}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: 16 },
});
