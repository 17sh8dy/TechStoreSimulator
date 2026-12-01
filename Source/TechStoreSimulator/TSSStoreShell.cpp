#include "TSSStoreShell.h"
#include "TSSBusinessSubsystem.h"
#include "TSSProducts.h"
#include "TSSStoreLayout.h"
#include "Components/PointLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "EngineUtils.h"

namespace
{
	constexpr int32 MaxLights = 8;
	constexpr float WallT = 20.f;
	constexpr float WallH = 320.f;
	const TSSStoreLayout::EAnchor Anchors[] = { TSSStoreLayout::EAnchor::Back, TSSStoreLayout::EAnchor::Left, TSSStoreLayout::EAnchor::Right };
}

ATSSStoreShell::ATSSStoreShell()
{
	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	const FLinearColor Wall(0.62f, 0.62f, 0.65f);
	Floor = Box(TEXT("Floor"), FLinearColor(0.42f, 0.44f, 0.48f));
	Ceiling = Box(TEXT("Ceiling"), FLinearColor(0.72f, 0.72f, 0.75f));
	WallBack = Box(TEXT("WallBack"), Wall);
	WallLeft = Box(TEXT("WallLeft"), Wall);
	WallRight = Box(TEXT("WallRight"), Wall);
	WallFrontA = Box(TEXT("WallFrontA"), Wall);
	WallFrontB = Box(TEXT("WallFrontB"), Wall);
	Lintel = Box(TEXT("Lintel"), Wall);
	FeatureWall = Box(TEXT("FeatureWall"), FLinearColor(0.035f, 0.06f, 0.2f), false);
	DoorMat = Box(TEXT("DoorMat"), FLinearColor(0.05f, 0.05f, 0.07f), false);
	SignBoard = Box(TEXT("SignBoard"), FLinearColor(0.03f, 0.04f, 0.08f), false);

	SignText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("SignText"));
	SignText->SetupAttachment(Root);
	SignText->SetWorldSize(34.f);
	SignText->SetHorizontalAlignment(EHTA_Center);
	SignText->SetVerticalAlignment(EVRTA_TextCenter);
	SignText->SetTextRenderColor(FColor(120, 190, 255));
	SignText->SetText(FText::FromString(TEXT("TECH STORE")));
	SignText->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	SignLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SignLight"));
	SignLight->SetupAttachment(Root);
	SignLight->SetMobility(EComponentMobility::Movable);
	SignLight->SetIntensityUnits(ELightUnits::Lumens);
	SignLight->SetIntensity(2200.f);
	SignLight->SetAttenuationRadius(260.f)   /* short: it casts no shadow, so a long reach would light the shop through the wall */;
	SignLight->SetLightColor(FLinearColor(0.62f, 0.8f, 1.f));
	SignLight->SetCastShadows(false);
	SignLight->SetVisibility(false);

	CeilingFill = CreateDefaultSubobject<UPointLightComponent>(TEXT("CeilingFill"));
	CeilingFill->SetupAttachment(Root);
	CeilingFill->SetMobility(EComponentMobility::Movable);
	CeilingFill->SetIntensityUnits(ELightUnits::Lumens);
	CeilingFill->SetIntensity(6.f);
	CeilingFill->SetAttenuationRadius(700.f);
	CeilingFill->SetSourceRadius(60.f);
	CeilingFill->SetLightColor(FLinearColor(1.f, 0.8f, 0.52f));
	CeilingFill->SetCastShadows(false);

	for (int32 i = 0; i < MaxLights; ++i)
	{
		const FString N = FString::FromInt(i);
		Lights.Add(CreateDefaultSubobject<URectLightComponent>(*(TEXT("RectLight") + N)));
		Lights[i]->SetupAttachment(Root);
		Lights[i]->SetMobility(EComponentMobility::Movable); // static lights would need a bake
		Lights[i]->SetIntensityUnits(ELightUnits::Lumens);
		Lights[i]->SetIntensity(32.f);
		Lights[i]->SetAttenuationRadius(800.f);
		Lights[i]->SetSourceWidth(120.f);
		Lights[i]->SetSourceHeight(60.f);
		Lights[i]->SetBarnDoorAngle(88.f);
		Lights[i]->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));   // a ceiling panel shines down
		Lights[i]->SetLightColor(FLinearColor(1.f, 0.82f, 0.56f));   // warm, a little yellow
		LightPanels.Add(Box(*(TEXT("LightPanel") + N), FLinearColor(1.f, 0.9f, 0.68f), false));
	}
	for (int32 i = 0; i < 4; ++i)
	{
		Skirting.Add(Box(*(TEXT("Skirting") + FString::FromInt(i)), FLinearColor(0.02f, 0.02f, 0.03f), false));
	}
	const FLinearColor PosterColors[2] = { FLinearColor(0.85f, 0.12f, 0.12f), FLinearColor(0.95f, 0.72f, 0.08f) };
	const TCHAR* PosterLines[2] = { TEXT("SALE\n-20%"), TEXT("NEW\n5G PHONES") };
	for (int32 i = 0; i < 2; ++i)
	{
		const FString N = FString::FromInt(i);
		Posters.Add(Box(*(TEXT("Poster") + N), PosterColors[i], false));
		UTextRenderComponent* T = CreateDefaultSubobject<UTextRenderComponent>(*(TEXT("PosterText") + N));
		T->SetupAttachment(Root);
		T->SetWorldSize(11.f);
		T->SetHorizontalAlignment(EHTA_Center);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetTextRenderColor(FColor(255, 255, 255));
		T->SetText(FText::FromString(PosterLines[i]));
		T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PosterTexts.Add(T);
	}

	// ---- stockroom (hidden until the storage upgrade) ----
	BackWallA = Box(TEXT("BackWallA"), Wall);
	BackWallB = Box(TEXT("BackWallB"), Wall);
	BackLintel = Box(TEXT("BackLintel"), Wall);
	FeatureWallB = Box(TEXT("FeatureWallB"), FLinearColor(0.035f, 0.06f, 0.2f), false);
	StockFloor = Box(TEXT("StockFloor"), FLinearColor(0.36f, 0.36f, 0.37f));
	StockCeiling = Box(TEXT("StockCeiling"), FLinearColor(0.6f, 0.6f, 0.62f));
	StockWallBack = Box(TEXT("StockWallBack"), Wall);
	StockWallLeft = Box(TEXT("StockWallLeft"), Wall);
	StockWallRight = Box(TEXT("StockWallRight"), Wall);
	StockLightPanel = Box(TEXT("StockLightPanel"), FLinearColor(1.f, 0.95f, 0.85f), false);
	auto Inst = [this](const TCHAR* Name, const FLinearColor& Color, bool bCollide)
	{
		UInstancedStaticMeshComponent* I = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		I->SetupAttachment(GetRootComponent());
		I->SetStaticMesh(TSSCubeMesh());
		if (!bCollide) I->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Parts.Add(I);
		PartColors.Add(Color);
		return I;
	};
	RackFrames = Inst(TEXT("RackFrames"), FLinearColor(0.04f, 0.12f, 0.45f), true);   // blue steel uprights
	RackShelves = Inst(TEXT("RackShelves"), FLinearColor(0.5f, 0.5f, 0.52f), true);   // grey shelf decks
	StockBoxes = Inst(TEXT("StockBoxes"), FLinearColor(0.46f, 0.31f, 0.16f), false);  // cardboard
	StockLight = CreateDefaultSubobject<URectLightComponent>(TEXT("StockLight"));
	StockLight->SetupAttachment(Root);
	StockLight->SetMobility(EComponentMobility::Movable);
	StockLight->SetIntensityUnits(ELightUnits::Lumens);
	StockLight->SetIntensity(70.f);
	StockLight->SetAttenuationRadius(700.f);
	StockLight->SetSourceWidth(120.f);
	StockLight->SetSourceHeight(60.f);
	StockLight->SetBarnDoorAngle(88.f);
	StockLight->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
	StockLight->SetLightColor(FLinearColor(1.f, 0.9f, 0.75f));   // cooler than the shop: a working room

	Layout(0);
}

UStaticMeshComponent* ATSSStoreShell::Box(const TCHAR* Name, FLinearColor Color, bool bCollide)
{
	UStaticMeshComponent* P = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	P->SetupAttachment(GetRootComponent());
	P->SetStaticMesh(TSSCubeMesh());
	if (!bCollide) P->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Parts.Add(P);
	PartColors.Add(Color);
	return P;
}

void ATSSStoreShell::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	for (int32 i = 0; i < Parts.Num() && i < PartColors.Num(); ++i)
	{
		if (Parts[i]) TSSApplyColor(Parts[i], PartColors[i]);
	}
	Layout(CurrentStage);
}

void ATSSStoreShell::Layout(int32 Stage)
{
	using namespace TSSStoreLayout;
	const float Bx = BackX(Stage), Hw = HalfWidth(Stage), L = Length(Stage);
	const float Cx = (Bx + FrontX) * 0.5f;
	auto Place = [](UStaticMeshComponent* C, FVector Loc, FVector Size)
	{
		C->SetRelativeLocation(Loc);
		C->SetRelativeScale3D(Size / 100.f);
	};

	Place(Floor, FVector(Cx, 0.f, -3.f), FVector(L, 2.f * Hw, 6.f));
	Place(Ceiling, FVector(Cx, 0.f, WallH + 10.f), FVector(L + 2.f * WallT, 2.f * Hw + 2.f * WallT, 20.f));
	Place(WallBack, FVector(Bx - WallT * 0.5f, 0.f, WallH * 0.5f), FVector(WallT, 2.f * Hw + 2.f * WallT, WallH));
	// With the stockroom the back wall is two pieces and a lintel round a doorway in its middle.
	{
		const float SegLenB = Hw + WallT - BackDoorHalf;
		const float SegYB = BackDoorHalf + SegLenB * 0.5f;
		Place(BackWallA, FVector(Bx - WallT * 0.5f, -SegYB, WallH * 0.5f), FVector(WallT, SegLenB, WallH));
		Place(BackWallB, FVector(Bx - WallT * 0.5f, SegYB, WallH * 0.5f), FVector(WallT, SegLenB, WallH));
		Place(BackLintel, FVector(Bx - WallT * 0.5f, 0.f, WallH - 50.f), FVector(WallT, 2.f * BackDoorHalf, 100.f));
	}
	Place(WallLeft, FVector(Cx, -(Hw + WallT * 0.5f), WallH * 0.5f), FVector(L + 2.f * WallT, WallT, WallH));
	Place(WallRight, FVector(Cx, Hw + WallT * 0.5f, WallH * 0.5f), FVector(L + 2.f * WallT, WallT, WallH));
	const float SegLen = Hw + WallT - DoorHalfGap;
	const float SegY = DoorHalfGap + SegLen * 0.5f;
	Place(WallFrontA, FVector(FrontX + WallT * 0.5f, -SegY, WallH * 0.5f), FVector(WallT, SegLen, WallH));
	Place(WallFrontB, FVector(FrontX + WallT * 0.5f, SegY, WallH * 0.5f), FVector(WallT, SegLen, WallH));
	Place(Lintel, FVector(FrontX + WallT * 0.5f, 0.f, WallH - 40.f), FVector(WallT, 2.f * DoorHalfGap, 80.f));

	// Decor that makes it feel like a shop: a painted feature wall, skirting, a door mat, a sign, posters.
	if (bStockroom)
	{
		// The feature wall stops either side of the doorway.
		const float FLen = Hw - BackDoorHalf;
		Place(FeatureWall, FVector(Bx + 1.5f, -(BackDoorHalf + FLen * 0.5f), 125.f), FVector(3.f, FLen, 250.f));
		Place(FeatureWallB, FVector(Bx + 1.5f, BackDoorHalf + FLen * 0.5f, 125.f), FVector(3.f, FLen, 250.f));
	}
	else
	{
		Place(FeatureWall, FVector(Bx + 1.5f, 0.f, 125.f), FVector(3.f, 2.f * Hw, 250.f));
	}
	Place(DoorMat, FVector(FrontX - 60.f, 0.f, 0.8f), FVector(90.f, 2.f * DoorHalfGap, 1.6f));
	if (bStockroom)
	{
		const float SLen = Hw - BackDoorHalf;
		Place(Skirting[0], FVector(Bx + 1.f, -(BackDoorHalf + SLen * 0.5f), 6.f), FVector(2.f, SLen, 12.f));
		Place(Skirting[3], FVector(Bx + 1.f, BackDoorHalf + SLen * 0.5f, 6.f), FVector(2.f, SLen, 12.f));
	}
	else
	{
		Place(Skirting[0], FVector(Bx + 1.f, 0.f, 6.f), FVector(2.f, 2.f * Hw, 12.f));
	}
	Place(Skirting[1], FVector(Cx, -Hw + 1.f, 6.f), FVector(L, 2.f, 12.f));
	Place(Skirting[2], FVector(Cx, Hw - 1.f, 6.f), FVector(L, 2.f, 12.f));
	Skirting[3]->SetVisibility(bStockroom);
	Place(SignBoard, FVector(FrontX + WallT + 3.f, 0.f, 285.f), FVector(6.f, 2.f * DoorHalfGap + 160.f, 50.f));
	SignText->SetRelativeLocation(FVector(FrontX + WallT + 6.6f, 0.f, 285.f));
	SignLight->SetRelativeLocation(FVector(FrontX + WallT + 90.f, 0.f, 330.f));
	for (int32 i = 0; i < Posters.Num(); ++i)
	{
		const float Y = (i == 0 ? -1.f : 1.f) * Hw * 0.55f;
		Place(Posters[i], FVector(Bx + 4.f, Y, 190.f), FVector(1.5f, 56.f, 76.f));
		PosterTexts[i]->SetRelativeLocation(FVector(Bx + 5.2f, Y, 190.f));
	}

	CeilingFill->SetRelativeLocation(FVector(Cx, 0.f, WallH - 110.f));
	// Ceiling lights: more of them as the shop grows.
	const int32 Cols = LightColumns(Stage);
	for (int32 i = 0; i < MaxLights; ++i)
	{
		const bool bOn = i < Cols * 2;
		if (!Lights[i]) continue;
		Lights[i]->SetVisibility(bOn);
		LightPanels[i]->SetVisibility(bOn);
		if (!bOn) continue;
		const float X = Bx + (i % Cols + 0.5f) * (L / Cols);
		const float Y = (i / Cols == 0 ? -1.f : 1.f) * Hw * 0.5f;
		Lights[i]->SetRelativeLocation(FVector(X, Y, WallH - 6.f));
		Place(LightPanels[i], FVector(X, Y, WallH - 1.f), FVector(120.f, 60.f, 3.f));
	}
	LayoutStockroom(Stage);
}

void ATSSStoreShell::LayoutStockroom(int32 Stage)
{
	using namespace TSSStoreLayout;
	const float Bx = BackX(Stage);
	auto Place = [](UStaticMeshComponent* C, FVector Loc, FVector Size)
	{
		C->SetRelativeLocation(Loc);
		C->SetRelativeScale3D(Size / 100.f);
	};
	auto Show = [](UStaticMeshComponent* C, bool bOn, bool bCollide)
	{
		C->SetVisibility(bOn);
		C->SetCollisionEnabled(bOn && bCollide ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	};
	// Whole back wall, or the doorway version of it.
	Show(WallBack, !bStockroom, true);
	Show(BackWallA, bStockroom, true);
	Show(BackWallB, bStockroom, true);
	Show(BackLintel, bStockroom, true);
	Show(FeatureWallB, bStockroom, false);
	for (UStaticMeshComponent* C : { StockFloor.Get(), StockCeiling.Get(), StockWallBack.Get(), StockWallLeft.Get(), StockWallRight.Get() })
		Show(C, bStockroom, true);
	Show(StockLightPanel, bStockroom, false);
	Show(RackFrames, bStockroom, true);
	Show(RackShelves, bStockroom, true);
	Show(StockBoxes, bStockroom, false);
	StockLight->SetVisibility(bStockroom);

	// The room: inside from X0 (its back) to X1 (the shop's back wall), +-StockHalfWidth across.
	const float X1 = Bx - WallT, X0 = X1 - StockDepth, Cx = (X0 + X1) * 0.5f, Hw = StockHalfWidth;
	Place(StockFloor, FVector(Cx, 0.f, -3.f), FVector(StockDepth, 2.f * Hw, 6.f));
	Place(StockCeiling, FVector(Cx - WallT * 0.5f, 0.f, WallH + 10.f), FVector(StockDepth + WallT, 2.f * Hw + 2.f * WallT, 20.f));
	Place(StockWallBack, FVector(X0 - WallT * 0.5f, 0.f, WallH * 0.5f), FVector(WallT, 2.f * Hw + 2.f * WallT, WallH));
	Place(StockWallLeft, FVector(Cx - WallT * 0.5f, -(Hw + WallT * 0.5f), WallH * 0.5f), FVector(StockDepth + WallT, WallT, WallH));
	Place(StockWallRight, FVector(Cx - WallT * 0.5f, Hw + WallT * 0.5f, WallH * 0.5f), FVector(StockDepth + WallT, WallT, WallH));
	Place(StockLightPanel, FVector(Cx, 0.f, WallH - 1.f), FVector(120.f, 60.f, 3.f));
	StockLight->SetRelativeLocation(FVector(Cx, 0.f, WallH - 6.f));

	// Racks: one along each side wall and one across the back, steel uprights and four decks each.
	RackFrames->ClearInstances();
	RackShelves->ClearInstances();
	BoxSpots.Reset();
	constexpr float RackDepth = 60.f, Post = 6.f, Top = 210.f;
	const float Decks[] = { 15.f, 72.f, 129.f, 186.f };
	struct FRack { FVector2D C; float Len; bool bAlongX; };
	const FRack Racks[] = {
		{ FVector2D(Cx - 60.f, -(Hw - RackDepth * 0.5f - 5.f)), StockDepth - 200.f, true },   // left wall, clear of the doorway end
		{ FVector2D(Cx - 60.f, Hw - RackDepth * 0.5f - 5.f), StockDepth - 200.f, true },      // right wall
		{ FVector2D(X0 + RackDepth * 0.5f + 5.f, 0.f), 2.f * Hw - 2.f * RackDepth - 40.f, false } };  // across the back
	auto Add = [](UInstancedStaticMeshComponent* I, FVector C, FVector Size) { I->AddInstance(FTransform(FRotator::ZeroRotator, C, Size / 100.f)); };
	for (const FRack& R : Racks)
	{
		const FVector2D Along = R.bAlongX ? FVector2D(1.f, 0.f) : FVector2D(0.f, 1.f);
		const FVector2D Across = R.bAlongX ? FVector2D(0.f, 1.f) : FVector2D(1.f, 0.f);
		const FVector Size = R.bAlongX ? FVector(R.Len, RackDepth, 4.f) : FVector(RackDepth, R.Len, 4.f);
		for (const float A : { -0.5f, 0.5f })
			for (const float B : { -0.5f, 0.5f })
			{
				const FVector2D P = R.C + Along * (A * (R.Len - Post)) + Across * (B * (RackDepth - Post));
				Add(RackFrames, FVector(P.X, P.Y, Top * 0.5f), FVector(Post, Post, Top));
			}
		for (const float Z : Decks)
		{
			Add(RackShelves, FVector(R.C.X, R.C.Y, Z), Size);
			// Box spots on this deck: 40 x 30 x 28 cm boxes, 45 cm apart.
			const int32 N = FMath::FloorToInt((R.Len - 20.f) / 45.f);
			for (int32 k = 0; k < N; ++k)
			{
				const FVector2D P = R.C + Along * (-(R.Len - 20.f) * 0.5f + 22.5f + k * 45.f);
				BoxSpots.Add(FVector(P.X, P.Y, Z + 2.f + 14.f));
			}
		}
	}
	RefreshStockBoxes();
}

void ATSSStoreShell::RefreshStockBoxes()
{
	if (!StockBoxes) return;
	StockBoxes->ClearInstances();
	if (!bStockroom) return;
	const UWorld* World = GetWorld();
	const UTSSBusinessSubsystem* Biz = World ? World->GetSubsystem<UTSSBusinessSubsystem>() : nullptr;
	const int32 Stored = Biz ? Biz->GetStoredTotal() : 0;
	const int32 Boxes = FMath::Min(BoxSpots.Num(), FMath::DivideAndRoundUp(Stored, StockUnitsPerBox));
	for (int32 i = 0; i < Boxes; ++i)
	{
		// A little jitter so they look stacked by hand.
		const FVector P = BoxSpots[i] + FVector(((i * 37) % 7 - 3) * 0.6f, ((i * 53) % 5 - 2) * 0.8f, 0.f);
		const float Yaw = ((i * 29) % 9 - 4) * 1.2f;
		StockBoxes->AddInstance(FTransform(FRotator(0.f, Yaw, 0.f), P, FVector(0.40f, 0.30f, 0.28f)));
	}
}

int32 ATSSStoreShell::GetStockBoxCount() const
{
	return StockBoxes ? StockBoxes->GetInstanceCount() : 0;
}

void ATSSStoreShell::SetNightLights(bool bOn)
{
	bSignLightOn = bOn;
	SignLight->SetVisibility(bOn);
}

void ATSSStoreShell::ApplyStage(int32 Stage, bool bInitial)
{
	Stage = TSSStoreLayout::ClampStage(Stage);
	if (Stage != CurrentStage)
	{
		// Slide everything that lives against a wall by how far that wall moved.
		for (const TSSStoreLayout::EAnchor A : Anchors)
		{
			const FVector Delta = TSSStoreLayout::AnchorDelta(A, Stage) - TSSStoreLayout::AnchorDelta(A, CurrentStage);
			if (Delta.IsNearlyZero()) continue;
			for (TActorIterator<AActor> It(GetWorld()); It; ++It)
			{
				AActor* Actor = *It;
				if (!Actor->ActorHasTag(TSSStoreLayout::AnchorTag(A))) continue;
				// Shelves bought as upgrades are spawned already at the right stage position at load time.
				if (bInitial && Actor->ActorHasTag(TEXT("TSSUpgrade"))) continue;
				Actor->AddActorWorldOffset(Delta);
			}
		}
		CurrentStage = Stage;
	}
	Layout(CurrentStage);
}

void ATSSStoreShell::BeginPlay()
{
	Super::BeginPlay();
	// Colour every part again: the copy saved in the map may predate parts added since (e.g. the stockroom).
	for (int32 i = 0; i < Parts.Num() && i < PartColors.Num(); ++i)
	{
		if (Parts[i]) TSSApplyColor(Parts[i], PartColors[i]);
	}
	UTSSBusinessSubsystem* Biz = GetWorld()->GetSubsystem<UTSSBusinessSubsystem>();
	if (!Biz) return;
	BizHandle = Biz->OnChanged.AddUObject(this, &ATSSStoreShell::OnBusinessChanged);
	bStockroom = Biz->HasUpgrade(TEXT("storage"));
	ApplyStage(Biz->GetStoreStage(), true);
	ShowStoreName(Biz->GetStoreName());
}

void ATSSStoreShell::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		if (UTSSBusinessSubsystem* Biz = World->GetSubsystem<UTSSBusinessSubsystem>()) Biz->OnChanged.Remove(BizHandle);
	}
	Super::EndPlay(Reason);
}

void ATSSStoreShell::OnBusinessChanged()
{
	if (UTSSBusinessSubsystem* Biz = GetWorld()->GetSubsystem<UTSSBusinessSubsystem>())
	{
		const bool bRoomChanged = Biz->HasUpgrade(TEXT("storage")) != bStockroom;
		bStockroom = Biz->HasUpgrade(TEXT("storage"));
		if (Biz->GetStoreStage() != CurrentStage) ApplyStage(Biz->GetStoreStage(), false);
		else if (bRoomChanged) Layout(CurrentStage);
		else RefreshStockBoxes();
		ShowStoreName(Biz->GetStoreName());
	}
}

void ATSSStoreShell::ShowStoreName(const FString& Name)
{
	if (!SignText) return;
	const FString Upper = Name.ToUpper();
	if (SignText->Text.ToString() == Upper) return;
	SignText->SetText(FText::FromString(Upper));
	SignText->SetWorldSize(FMath::Min(34.f, 300.f / (FMath::Max(Upper.Len(), 1) * 0.62f)));   // long names shrink to fit the board
}
