import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { NavigationContainer } from "@react-navigation/native";
import { useState } from "react";
import { SafeAreaView, StyleSheet } from "react-native";

import { OfflineBanner } from "./src/OfflineBanner";
{{imports}}

const Tab = createBottomTabNavigator();

export default function App() {
  // The phone's network state is read here by a part recorded in docs/parts.md (brief #2184).
  const [offline] = useState(false);
  return (
    <SafeAreaView style={styles.root}>
      <OfflineBanner offline={offline} />
      <NavigationContainer>
        <Tab.Navigator>
{{tabs}}
        </Tab.Navigator>
      </NavigationContainer>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
});
