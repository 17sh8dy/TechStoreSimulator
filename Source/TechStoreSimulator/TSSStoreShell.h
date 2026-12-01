#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TSSStoreShell.generated.h"

class UPointLightComponent;
class URectLightComponent;
class UStaticMeshComponent;
class UTextRenderComponent;

/**
 * The building itself: floor, walls, ceiling, lights, door sign and decor, generated for the current size stage
 * (see TSSStoreLayout.h). Buying an expansion in StoreDesk moves the walls outward and slides every wall-anchored
 * actor (tagged TSSAnchorBack / TSSAnchorLeft / TSSAnchorRight) with them.
 */
UCLASS()
class ATSSStoreShell : public AActor
{
	GENERATED_BODY()

public:
	ATSSStoreShell();
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Rebuilds the walls for `Stage` and slides anchored actors by the difference from the stage they were at.
	 *  bInitial: first application at load - upgrade shelves are already spawned in place, so they are skipped. */
	void ApplyStage(int32 Stage, bool bInitial);
	int32 GetStage() const { return CurrentStage; }

	/** Night lights: a floodlight on the "TECH STORE" sign over the door. */
	void SetNightLights(bool bOn);
	bool IsSignLightOn() const { return bSignLightOn; }

	/**
	 * The stockroom: with the Back-Room Storage upgrade ("storage") a doorway opens in the middle of the back wall into a
	 * 6 x 6 m room behind it (it moves back with the wall as the shop grows). Its racks show what is stored as boxes,
	 * one box per StockUnitsPerBox units.
	 */
	bool IsStockroomOpen() const { return bStockroom; }
	int32 GetStockBoxCount() const;
	static constexpr float StockDepth = 600.f;      // inside, front to back
	static constexpr float StockHalfWidth = 300.f;  // inside
	static constexpr float BackDoorHalf = 55.f;     // half the doorway in the back wall
	static constexpr int32 StockUnitsPerBox = 5;

private:
	UStaticMeshComponent* Box(const TCHAR* Name, FLinearColor Color, bool bCollide = true);
	void Layout(int32 Stage);
	void OnBusinessChanged();
	/** The sign over the door reads the store's name, sized to fit the board. */
	void ShowStoreName(const FString& Name);

	// Transient: rebuilt by the constructor, so a shell saved in a map before new parts were added still lines up with PartColors.
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY() TObjectPtr<class UPointLightComponent> SignLight;
	UPROPERTY(Transient) TObjectPtr<class UPointLightComponent> CeilingFill;   // soft bounce so the ceiling is not black
	bool bSignLightOn = false;
	TArray<FLinearColor> PartColors;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Floor;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Ceiling;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WallBack;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WallLeft;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WallRight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WallFrontA;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WallFrontB;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Lintel;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> FeatureWall;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> DoorMat;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> SignBoard;
	UPROPERTY() TObjectPtr<UTextRenderComponent> SignText;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> LightPanels;
	UPROPERTY(Transient) TArray<TObjectPtr<URectLightComponent>> Lights;   // Transient: the map must not keep stale pointers from an older light type
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Skirting;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Posters;
	UPROPERTY() TArray<TObjectPtr<UTextRenderComponent>> PosterTexts;

	// ---- stockroom (shown with the storage upgrade) ----
	void LayoutStockroom(int32 Stage);
	void RefreshStockBoxes();
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BackWallA;      // the back wall either side of the doorway
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BackWallB;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> BackLintel;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> FeatureWallB;   // the feature wall's second half, beside the doorway
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockFloor;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockCeiling;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockWallBack;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockWallLeft;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockWallRight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> StockLightPanel;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> RackFrames;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> RackShelves;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> StockBoxes;
	UPROPERTY(Transient) TObjectPtr<URectLightComponent> StockLight;
	/** Box spots on the racks, in shell space (filled in order as stock grows). */
	TArray<FVector> BoxSpots;
	bool bStockroom = false;

	int32 CurrentStage = 0;
	FDelegateHandle BizHandle;
};
