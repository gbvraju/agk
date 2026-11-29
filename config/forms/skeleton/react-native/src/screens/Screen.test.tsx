import { render, screen } from "@testing-library/react-native";

import { {{name}}, STATES } from "../{{name}}";

describe("{{title}}", () => {
  it.each(STATES)("renders its %s state", async (state) => {
    await render(<{{name}} state={state} />);
    expect(screen.getByText("{{title}}")).toBeTruthy();
  });

  it("shows the offline banner when offline", async () => {
    await render(<{{name}} state="offline" />);
    expect(screen.getByRole("alert")).toBeTruthy();
  });
});
